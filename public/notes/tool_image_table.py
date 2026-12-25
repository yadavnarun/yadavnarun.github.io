"""Your agent's tool returns a screenshot. Does the model get an image, base64 text, or nothing?

Runs the real agent loop of every framework you have installed against a dummy LLM server on
127.0.0.1, reads the request that goes out, and prints what happened to the image. No API key,
no real model, no files written. The screenshot is generated: 1280 x 800, about 230 KB.

    python tool_image_table.py              everything it can import
    python tool_image_table.py langchain    only rows whose name contains "langchain"

Looks for: anthropic, google-genai, langchain (+ langchain-openai, langchain-anthropic),
livekit-agents, mcp 2.x, openai-agents (+ litellm), pydantic-ai. Skips what isn't there.

  image            an image part inside the tool result, same bytes as the tool returned
  image, user msg  the image was moved to a user message after the tool result
  image, but       an image part in a Chat Completions tool message. OpenAI documents text only there
  TEXT             the file went out as text (characters, estimated tokens)
  WRONG SHAPE      the file is in the tool result, but not as text or image blocks the API documents
  MISSING          no trace of the image in the request
  ERROR            the framework raised before sending

The dummy accepts everything. It can't tell you whether the real API would reject a request.
Tokens are estimates: characters / 1.48 for base64 and / 1.76 for Python's b'...' text. Those are
the o200k_base ratios for this image. Other models use other tokenizers.
"""
import asyncio, base64, json, logging, os, random, re, socket, struct, sys, threading, warnings, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version

os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false",
                  LANGSMITH_TRACING_V2="false",
                  PYDANTIC_AI_NO_BANNER="1", LITELLM_LOCAL_MODEL_COST_MAP="True", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1",
                  OPENAI_API_KEY="dummy", ANTHROPIC_API_KEY="dummy", GEMINI_API_KEY="dummy")
for name in ("GOOGLE_API_KEY", "GOOGLE_GENAI_USE_VERTEXAI", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(name, None)
logging.disable(logging.CRITICAL)
warnings.filterwarnings("ignore")


def fake_screenshot(width=1280, height=800):
    """A window with a grey bar, a white page and a noisy 'photo'. Noise, because flat colour compresses to nothing."""
    rnd, rows = random.Random(7), []
    for y in range(height):
        row = bytearray((b"\x33\x3a\x45" if y < 60 else b"\xf6\xf6\xf4") * width)
        if 120 <= y < 400:
            row[3 * 80:3 * 350] = rnd.randbytes(3 * 270)
        rows.append(b"\0" + bytes(row))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


PNG = fake_screenshot()
B64 = base64.b64encode(PNG).decode()
URL = "data:image/png;base64," + B64
MCP_DICT = {"type": "image", "data": B64, "mimeType": "image/png"}
REQUESTS = []


# ---- the dummy LLM: first request -> "call the tool", second request -> remember it, say "done"
class DummyLLM(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        done = tool_result(self.path, body) is not None
        if done:
            REQUESTS.append((self.path, body))
        if "generateContent" in self.path:
            part = {"text": "done"} if done else {"functionCall": {"id": "c1", "name": "screenshot", "args": {}}}
            out = {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}]}
        elif self.path.split("?")[0].endswith("/messages"):
            block = {"type": "text", "text": "done"} if done else {"type": "tool_use", "id": "toolu_1", "name": "screenshot", "input": {}}
            out = {"id": "m1", "type": "message", "role": "assistant", "model": "dummy", "content": [block], "stop_sequence": None,
                   "stop_reason": "end_turn" if done else "tool_use", "usage": {"input_tokens": 1, "output_tokens": 1}}
            if body.get("stream"):
                delta = {"type": "text_delta", "text": "done"} if done else {"type": "input_json_delta", "partial_json": "{}"}
                events = [{"type": "message_start", "message": {**out, "content": [], "stop_reason": None}},
                          {"type": "content_block_start", "index": 0, "content_block": {**block, "text": ""} if done else block},
                          {"type": "content_block_delta", "index": 0, "delta": delta}, {"type": "content_block_stop", "index": 0},
                          {"type": "message_delta", "delta": {"stop_reason": out["stop_reason"], "stop_sequence": None}, "usage": {"output_tokens": 1}},
                          {"type": "message_stop"}]
                return self.reply("".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events), "text/event-stream")
        elif self.path.endswith("/responses"):
            item = {"type": "message", "id": "m1", "role": "assistant", "status": "completed",
                    "content": [{"type": "output_text", "text": "done", "annotations": []}]} if done else {
                "type": "function_call", "id": "f1", "call_id": "c1", "name": "screenshot", "arguments": "{}", "status": "completed"}
            out = {"id": "r1", "object": "response", "created_at": 1, "status": "completed", "model": "dummy", "output": [item],
                   "tools": [], "tool_choice": "auto", "parallel_tool_calls": False,
                   "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2, "input_tokens_details": {"cached_tokens": 0},
                             "output_tokens_details": {"reasoning_tokens": 0}}}
        else:
            message, end = {"role": "assistant", "content": "done"}, "stop"
            if not done:
                message, end = {"role": "assistant", "content": None, "tool_calls": [{"index": 0, "id": "c1", "type": "function",
                                "function": {"name": "screenshot", "arguments": "{}"}}]}, "tool_calls"
            out = {"id": "r1", "object": "chat.completion", "created": 1, "model": "dummy",
                   "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
                   "choices": [{"index": 0, "message": message, "finish_reason": end}]}
            if body.get("stream"):
                first = {**out, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": message, "finish_reason": None}]}
                last = {**first, "choices": [{"index": 0, "delta": {}, "finish_reason": end}]}
                return self.reply("".join(f"data: {json.dumps(c)}\n\n" for c in (first, last)) + "data: [DONE]\n\n", "text/event-stream")
        self.reply(json.dumps(out), "application/json")

    def reply(self, text, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(text.encode())))
        self.end_headers()
        self.wfile.write(text.encode())


# ---- reading the request
def tool_result(path, body):
    """The tool's result as it stands in the request, or None if the tool hasn't run yet."""
    if "generateContent" in path:
        found = [p["functionResponse"] for c in body["contents"] for p in c.get("parts", []) if "functionResponse" in p]
    elif path.split("?")[0].endswith("/messages"):
        found = [b for m in body["messages"] if isinstance(m["content"], list) for b in m["content"] if b.get("type") == "tool_result"]
    elif path.endswith("/responses"):
        found = [i for i in body["input"] if isinstance(i, dict) and i.get("type") == "function_call_output"] if isinstance(body["input"], list) else []
    else:
        found = [m for m in body["messages"] if m["role"] == "tool"]
    return found[-1] if found else None


def is_our_image(text):
    try:
        return base64.b64decode(text.split("base64,")[-1].replace("-", "+").replace("_", "/")) == PNG
    except (ValueError, AttributeError):
        return False


def image_parts(node, path):
    """Image parts in the one shape each API documents."""
    if isinstance(node, list):
        return [p for item in node for p in image_parts(item, path)]
    if not isinstance(node, dict):
        return []
    data = None
    if "generateContent" in path:
        data = (node.get("inlineData") or node.get("inline_data") or {}).get("data")
        node = {k: v for k, v in node.items() if k != "response"}      # `response` is free-form JSON, not parts
    elif path.split("?")[0].endswith("/messages"):
        data = node["source"].get("data") if node.get("type") == "image" and isinstance(node.get("source"), dict) else None
    elif path.endswith("/responses"):
        data = node.get("image_url") if node.get("type") == "input_image" else None
    elif node.get("type") == "image_url":
        data = (node.get("image_url") or {}).get("url")
    if isinstance(data, str) and is_our_image(data):
        return [node]
    return [p for value in node.values() for p in image_parts(value, path)]


def texts(node, path):
    """What reaches the model as text. Gemini's `response` is JSON, so it counts whole."""
    if isinstance(node, str):
        return [node]
    if isinstance(node, list):
        return [t for item in node for t in texts(item, path)]
    if not isinstance(node, dict) or image_parts(node, path) == [node]:
        return []
    if "response" in node:
        return [json.dumps(node["response"], ensure_ascii=False)]
    if node.get("type") in ("text", "input_text"):
        return [node["text"]]
    inner = node.get("content", node.get("output"))
    return texts(inner, path) if isinstance(inner, (str, list)) else []


def holds_file(text):
    flat = text.replace("-", "+").replace("_", "/")
    return B64[4000:4200] in flat or "\\x89PNG" in text or "\x89PNG" in text or "\ufffdPNG" in text


def tokens(text):
    return f"~{round(len(text) / (1.76 if chr(92) + 'x89PNG' in text else 1.48), -3):,.0f} tokens"


def verdict(path, body):
    result = tool_result(path, body)
    text = " | ".join(texts(result, path))
    short = re.sub(r"\s+", " ", text if len(text) < 110 else text[:107] + "...")
    content = result.get("content", result.get("output"))
    if isinstance(content, list) and not all(isinstance(b, dict) and (b.get("type") in ("text", "input_text") or image_parts(b, path)) for b in content):
        shown = re.sub(r"[A-Za-z0-9+/=]{60,}", "...", json.dumps(content))
        return ("WRONG SHAPE" if B64[4000:4200] in json.dumps(content) or content == list(PNG) else "MISSING"), f"content: {shown[:90]}"
    if holds_file(text):
        return "TEXT", f"{len(text):,} chars, {tokens(text)}: {short[:60]}"
    if image_parts(result, path):
        return "image, but" if path.endswith("/chat/completions") else "image", f"+ text: {short}" if text else ""
    if image_parts(body, path):
        return "image, user msg", f"tool result says: {short}"
    return "MISSING", f"model gets: {short!r}"


# ---- one runner per framework
def make_tool(value, annotation=None):
    def screenshot():
        """Take a screenshot."""
        return value() if callable(value) else value
    screenshot.__annotations__ = {"return": annotation} if annotation else {}
    return screenshot


def anthropic_runner(value, base):
    from anthropic import Anthropic, beta_tool
    client = Anthropic(base_url=base, max_retries=0)
    client.beta.messages.tool_runner(model="claude-dummy", max_tokens=50, tools=[beta_tool(make_tool(value))],
                                     messages=[{"role": "user", "content": "go"}]).until_done()


def google_genai(value, base):
    from google import genai
    client = genai.Client(api_key="dummy", http_options={"base_url": base})
    client.models.generate_content(model="gemini-3-dummy", contents="go", config={"tools": [make_tool(value)]})


def genai_by_hand(value, base):
    """Automatic calling off, function response built yourself. The only way I found to send a real image."""
    from google import genai
    from google.genai import types
    client = genai.Client(api_key="dummy", http_options={"base_url": base})
    config = types.GenerateContentConfig(tools=[make_tool(None)], automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
    history = [types.UserContent("go")]
    reply = client.models.generate_content(model="gemini-3-dummy", contents=history, config=config)
    call = reply.function_calls[0]
    history += [reply.candidates[0].content, types.UserContent(types.Part.from_function_response(
        name=call.name, id=call.id, response={"output": "Login page"}, parts=[value]))]
    client.models.generate_content(model="gemini-3-dummy", contents=history, config=config)


def langchain(api, manual=False):
    def run(value, base):
        from langchain.agents import create_agent
        from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
        from langchain_core.tools import tool
        if api == "anthropic":
            from langchain_anthropic import ChatAnthropic
            model = ChatAnthropic(model="claude-dummy", base_url=base, max_tokens=50, max_retries=0)
        else:
            from langchain_openai import ChatOpenAI
            model = ChatOpenAI(model="dummy", base_url=base + "/v1", use_responses_api=api == "responses", max_retries=0)
        if manual:
            call = {"name": "screenshot", "args": {}, "id": "c1"}
            return model.invoke([HumanMessage("go"), AIMessage("", tool_calls=[call]), ToolMessage(value, tool_call_id="c1")])
        create_agent(model, tools=[tool(make_tool(value))]).invoke({"messages": [("user", "go")]})
    return run


def openai_agents(api):
    def run(value, base, servers=()):
        from agents import Agent, OpenAIChatCompletionsModel, OpenAIResponsesModel, Runner, function_tool
        from openai import AsyncOpenAI
        if api == "litellm":
            from agents.extensions.models.litellm_model import LitellmModel
            model = LitellmModel(model="openai/dummy", base_url=base + "/v1", api_key="dummy")
        else:
            kind = OpenAIChatCompletionsModel if api == "chat" else OpenAIResponsesModel
            model = kind(model="dummy", openai_client=AsyncOpenAI(base_url=base + "/v1", max_retries=0))
        agent = Agent(name="a", model=model, tools=[] if servers else [function_tool(make_tool(value))], mcp_servers=list(servers))
        job = Runner.run(agent, "go")
        return job if servers else asyncio.run(job)
    return run


def pydantic_ai(api, model_name="dummy"):
    def run(value, base):
        from pydantic_ai import Agent
        if api == "anthropic":
            from pydantic_ai.models.anthropic import AnthropicModel
            from pydantic_ai.providers.anthropic import AnthropicProvider
            model = AnthropicModel("claude-sonnet-4-5", provider=AnthropicProvider(api_key="dummy", base_url=base))
        elif api == "gemini":
            from pydantic_ai.models.google import GoogleModel
            from pydantic_ai.providers.google import GoogleProvider
            model = GoogleModel(model_name, provider=GoogleProvider(api_key="dummy", base_url=base))
        else:
            from pydantic_ai.models.openai import OpenAIChatModel, OpenAIResponsesModel
            from pydantic_ai.providers.openai import OpenAIProvider
            kind = OpenAIChatModel if api == "chat" else OpenAIResponsesModel
            model = kind("gpt-5.2", provider=OpenAIProvider(base_url=base + "/v1", api_key="dummy"))
        Agent(model, tools=[make_tool(value)]).run_sync("go")
    return run


def livekit(value, base, url=None):
    from livekit.agents import Agent, AgentSession, function_tool, inference

    async def screenshot():
        """Take a screenshot."""
        return value

    async def run():
        tools = [function_tool(screenshot)]
        if url:
            from livekit.agents.llm.mcp import MCPServerHTTP, MCPToolset
            tools = [MCPToolset(id="m", mcp_server=MCPServerHTTP(url=url))]
        model = inference.LLM("openai/gpt-5.2", base_url=base + "/v1", api_key="dummy", api_secret="d" * 40)
        async with AgentSession(llm=model) as session:
            await session.start(Agent(instructions="x", tools=tools), record=False)
            await session.run(user_input="go")
        await model.aclose()
    return run() if url else asyncio.run(run())


def via_mcp(client):
    """A real MCP server on loopback. `client` reads its result."""
    def run(value, base):
        async def go():
            import uvicorn
            from mcp import Client, ClientSession
            from mcp.client.streamable_http import streamable_http_client
            from mcp.server.mcpserver import MCPServer
            annotation, result = value
            server = MCPServer("demo", log_level="ERROR")
            server.tool()(make_tool(result, annotation))
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            web = uvicorn.Server(uvicorn.Config(server.streamable_http_app(), host="127.0.0.1", port=port, log_level="critical"))
            task = asyncio.create_task(web.serve())
            while not web.started:
                await asyncio.sleep(0.01)
            url = f"http://127.0.0.1:{port}/mcp"
            try:
                if client == "raw":
                    async with Client(url) as c:
                        r = (await c.call_tool("screenshot", {})).model_dump(mode="json", by_alias=True, exclude_none=True)
                    kinds = [b["type"] + (" (same bytes)" if b["type"] == "image" and is_our_image(b["data"]) else "") for b in r["content"]]
                    extra = f", structuredContent with {len(json.dumps(r['structuredContent'])):,} chars" if "structuredContent" in r else ""
                    words = " | ".join(b["text"][:70] for b in r["content"] if b["type"] == "text")
                    file_as_text = any(b["type"] == "text" and holds_file(b["text"]) for b in r["content"])
                    kind = "image" if any("same" in k for k in kinds) else "TEXT" if file_as_text else "MISSING"
                    REQUESTS.append((kind, f"blocks: {', '.join(kinds) or 'none'}{extra}" + (f": {words}" if words else "")))
                elif client.startswith("agents"):
                    from agents.mcp import MCPServerStreamableHttp
                    async with MCPServerStreamableHttp(params={"url": url}) as s:
                        await openai_agents(client.split()[1])(None, base, [s])
                elif client == "livekit":
                    await livekit(None, base, url)
                else:
                    async with streamable_http_client(url) as streams, ClientSession(*streams[:2]) as session:
                        await session.initialize()
                        if client == "anthropic":
                            from anthropic import AsyncAnthropic
                            from anthropic.lib.tools.mcp import async_mcp_tool
                            tools = [async_mcp_tool(t, session) for t in (await session.list_tools()).tools]
                            await AsyncAnthropic(base_url=base, max_retries=0).beta.messages.tool_runner(
                                model="claude-dummy", max_tokens=50, tools=tools, messages=[{"role": "user", "content": "go"}]).until_done()
                        else:
                            from google import genai
                            await genai.Client(api_key="dummy", http_options={"base_url": base}).aio.models.generate_content(
                                model="gemini-3-dummy", contents="go", config={"tools": [session]})
            finally:
                web.should_exit = True
                await task
        asyncio.run(go())
    return run


# ---- what the tool returns
COMMON = [("raw bytes", lambda: PNG), ("base64 string", lambda: B64), ("data URL string", lambda: URL),
          ("MCP-style dict", lambda: MCP_DICT)]


def mcp_block():
    from mcp.types import ImageContent
    return ImageContent.model_validate(MCP_DICT)


def own(framework):
    """Each framework's own way to say 'this is an image', and the near misses."""
    if framework == "anthropic":
        block = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": B64}}
        return [("MCP ImageContent object", mcp_block), ("image block, bare dict", lambda: block), ("[image block]", lambda: [block])]
    if framework == "genai":
        from google.genai import types
        return [("MCP ImageContent object", mcp_block), ("Part.from_bytes", lambda: types.Part.from_bytes(data=PNG, mime_type="image/png")),
                ("FunctionResponsePart", lambda: types.FunctionResponsePart.from_bytes(data=PNG, mime_type="image/png"))]
    if framework == "langchain":
        from langchain_core.messages.content import create_image_block
        block = create_image_block(base64=B64, mime_type="image/png")
        return [("[MCP-style dict]", lambda: [MCP_DICT]), ("MCP ImageContent object", mcp_block), ("image block, bare dict", lambda: block),
                ("[image block]", lambda: [block]), ("[image_url block]", lambda: [{"type": "image_url", "image_url": {"url": URL}}])]
    if framework == "agents":
        from agents import ToolOutputImage, ToolOutputText
        image = ToolOutputImage(image_url=URL)
        return [("MCP ImageContent object", mcp_block), ("ToolOutputImage", lambda: image),
                ("[ToolOutputText, Image]", lambda: [ToolOutputText(text="Login page, 1280x800"), image]),
                ("{'shot': ToolOutputImage}", lambda: {"shot": image})]
    if framework == "pydantic":
        from pydantic_ai import BinaryContent, ToolReturn
        image = BinaryContent(data=PNG, media_type="image/png")
        return [("MCP ImageContent object", mcp_block), ("BinaryContent", lambda: image), ("[str, BinaryContent]", lambda: ["Login page", image]),
                ("{'shot': BinaryContent}", lambda: {"shot": image}),
                ("ToolReturn(content=[image])", lambda: ToolReturn(return_value="Login page", content=[image]))]
    from livekit.agents.llm import ImageContent
    return [("ImageContent", lambda: ImageContent(image=URL)), ("[str, ImageContent]", lambda: ["Login page", ImageContent(image=URL)])]


def mcp_cases(everything=False):
    from mcp.server.mcpserver import Image
    from mcp.types import ImageContent
    few = [("Image(data=png)", lambda: (Image, lambda: Image(data=PNG, format="png"))),
           ("[str, Image]", lambda: (list, lambda: ["Login page", Image(data=PNG, format="png")])),
           ("base64 string", lambda: (str, lambda: B64))]
    return few + [("ImageContent", lambda: (ImageContent, mcp_block)), ("raw bytes, -> bytes", lambda: (bytes, lambda: PNG)),
                  ("raw bytes, no annotation", lambda: (None, lambda: PNG)), ("MCP-style dict", lambda: (dict, lambda: MCP_DICT)),
                  ("{'shot': Image}", lambda: (None, lambda: {"shot": Image(data=PNG, format="png")}))] if everything else few


RUNS = [  # label, package, runner, cases
    ("anthropic tool runner", "anthropic", anthropic_runner, lambda: COMMON + own("anthropic")),
    ("google-genai, automatic function calling", "google-genai", google_genai, lambda: COMMON + own("genai")),
    ("google-genai, function response by hand", "google-genai", genai_by_hand, lambda: own("genai")[2:]),
    ("langchain create_agent, Anthropic", "langchain-anthropic", langchain("anthropic"), lambda: COMMON + own("langchain")),
    ("langchain create_agent, OpenAI Chat Completions", "langchain-openai", langchain("chat"), lambda: COMMON + own("langchain")),
    ("langchain create_agent, OpenAI Responses", "langchain-openai", langchain("responses"), lambda: COMMON + own("langchain")),
    ("langchain ToolMessage by hand, OpenAI Responses", "langchain-openai", langchain("responses", True),
     lambda: [c for c in COMMON + own("langchain") if c[0] in ("base64 string", "[MCP-style dict]", "[image block]", "[image_url block]")]),
    ("livekit-agents, LiveKit Inference LLM", "livekit-agents", livekit, lambda: COMMON + own("livekit")),
    ("openai-agents, Chat Completions", "openai-agents", openai_agents("chat"), lambda: COMMON + own("agents")),
    ("openai-agents, LitellmModel", "openai-agents", openai_agents("litellm"), lambda: COMMON[1:2] + own("agents")[1:3]),
    ("openai-agents, Responses", "openai-agents", openai_agents("responses"), lambda: COMMON + own("agents")),
    ("pydantic-ai, Anthropic", "pydantic-ai-slim", pydantic_ai("anthropic"), lambda: COMMON + own("pydantic")),
    ("pydantic-ai, Gemini 2.5", "pydantic-ai-slim", pydantic_ai("gemini", "gemini-2.5-flash"), lambda: own("pydantic")[1:3]),
    ("pydantic-ai, Gemini 3", "pydantic-ai-slim", pydantic_ai("gemini", "gemini-3-flash-preview"), lambda: own("pydantic")[1:3]),
    ("pydantic-ai, OpenAI Chat Completions", "pydantic-ai-slim", pydantic_ai("chat"), lambda: COMMON + own("pydantic")),
    ("pydantic-ai, OpenAI Responses", "pydantic-ai-slim", pydantic_ai("responses"), lambda: COMMON + own("pydantic")),
    ("mcp server, what the client receives", "mcp", via_mcp("raw"), lambda: mcp_cases(True)),
    ("mcp -> anthropic async_mcp_tool", "anthropic", via_mcp("anthropic"), mcp_cases),
    ("mcp -> google-genai session as tool", "google-genai", via_mcp("genai"), mcp_cases),
    ("mcp -> livekit-agents MCPToolset", "livekit-agents", via_mcp("livekit"), mcp_cases),
    ("mcp -> openai-agents, Chat Completions", "openai-agents", via_mcp("agents chat"), mcp_cases),
    ("mcp -> openai-agents, Responses", "openai-agents", via_mcp("agents responses"), mcp_cases),
]


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    if not any(only in run[0] for run in RUNS):
        sys.exit("No row name contains that. The names are:\n  " + "\n  ".join(run[0] for run in RUNS))
    llm = ThreadingHTTPServer(("127.0.0.1", 0), DummyLLM)
    threading.Thread(target=llm.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{llm.server_port}"
    print(f"Test image: {len(PNG):,} bytes of PNG, {len(B64):,} characters as base64")
    for label, package, run, cases in RUNS:
        if only not in label:
            continue
        try:
            title, todo = f"{label} ({package} {version(package)})", cases()
        except Exception as e:
            print(f"\n== {label}: skipped, {type(e).__name__}: {str(e)[:80]}")
            continue
        print(f"\n== {title}")
        for name, value in todo:
            REQUESTS.clear()
            try:
                run(value(), base)
                kind, note = (REQUESTS[-1] if "what the client" in label else verdict(*REQUESTS[-1])) if REQUESTS else ("MISSING", "no second request")
            except Exception as e:
                while getattr(e, "exceptions", None):
                    e = e.exceptions[0]
                kind, note = "ERROR", f"{type(e).__name__}: {' '.join(str(e).split())[:120]}"
            print(f"  {name:28} {kind:16} {note}", flush=True)


if __name__ == "__main__":
    main()

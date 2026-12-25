"""Does the model see the Args section of your tool's docstring?

Gives one function, with its docstring written in several styles, to every agent framework you
have installed. Each framework sends its request to a dummy LLM server on 127.0.0.1, and the
script reads the tool schema out of that request. For MCP it reads the server's real tools/list
reply. No API key, no real model, nothing leaves your machine. The tool is made up.

    python tool_docstring_table.py                      the table, for everything it can import
    python tool_docstring_table.py langchain            only rows whose name contains "langchain"
    python tool_docstring_table.py openai-agents google the exact schema that was sent
    python tool_docstring_table.py openai-agents mine   the same for your own function, see MINE below

Cells: "param" = the text is on the parameter, "text" = it's inside the tool description, "GONE" =
it's nowhere in the request, "a/b" = query and limit differ. In the "both" column: whose text sits on
the parameter. In "rule-last" and "recipe": did a usage rule in the docstring reach the request?

Looks for: anthropic, google-genai, instructor, langchain + langchain-openai, livekit-agents,
mcp (2.x), openai-agents, pydantic-ai. Anything missing is skipped.
"""
import asyncio, json, logging, os, sys, threading, warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import PackageNotFoundError, version
from typing import Annotated

for name in ("ANTHROPIC_BASE_URL", "OPENAI_BASE_URL", "GOOGLE_GEMINI_BASE_URL", "GOOGLE_GENAI_USE_VERTEXAI",
             "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(name, None)
os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false",
                  PYDANTIC_AI_NO_BANNER="1", NO_PROXY="127.0.0.1", OPENAI_API_KEY="dummy")
from pydantic import BaseModel, Field

QUERY, LIMIT = "Customer name or order id like AC-1042.", "Most rows to return, 1 to 50."
FIELD_QUERY, FIELD_LIMIT = "FIELD TEXT for query.", "FIELD TEXT for limit."
SUMMARY = "Search orders."
GOOGLE = f"\n\nArgs:\n    query: {QUERY}\n    limit: {LIMIT}"
RETURNS = "\n\nReturns:\n    Matching orders, newest first."
PLAIN_SIG = ("str", "int")
FIELD_SIG = (f'Annotated[str, Field(description="{FIELD_QUERY}")]', f'Annotated[int, Field(description="{FIELD_LIMIT}")]')
CASES = {  # name: (docstring, (type of query, type of limit))
    "google": (SUMMARY + GOOGLE + RETURNS, PLAIN_SIG),
    "numpy": (f"{SUMMARY}\n\nParameters\n----------\nquery : str\n    {QUERY}\nlimit : int\n    {LIMIT}"
              "\n\nReturns\n-------\nstr\n    Matching orders, newest first.", PLAIN_SIG),
    "sphinx": (f"{SUMMARY}\n\n:param query: {QUERY}\n:param limit: {LIMIT}"
               "\n:returns: Matching orders, newest first.", PLAIN_SIG),
    "no-blank": (SUMMARY + GOOGLE[1:] + RETURNS, PLAIN_SIG),  # no empty line above Args:
    "bullets": (f"{SUMMARY}\n\nParameters:\n- query: {QUERY}\n- limit: {LIMIT}"
                "\n\nReturns:\n- Matching orders, newest first.", PLAIN_SIG),
    "wrong-name": (SUMMARY + GOOGLE.replace("limit:", "max_rows:") + RETURNS, PLAIN_SIG),
    "annotated": (SUMMARY, (f'Annotated[str, "{FIELD_QUERY}"]', f'Annotated[int, "{FIELD_LIMIT}"]')),
    "field": (SUMMARY, FIELD_SIG),
    "both": (SUMMARY + GOOGLE + RETURNS, FIELD_SIG),
    "both-same": (SUMMARY + GOOGLE + RETURNS, tuple(
        s.replace(FIELD_QUERY, QUERY).replace(FIELD_LIMIT, LIMIT) for s in FIELD_SIG)),
    "rule-last": (SUMMARY + GOOGLE + RETURNS + "\n\nRaises:\n    ValueError: The id is malformed."
                  "\n\nNever use this for refunds.", PLAIN_SIG),
    "recipe": (SUMMARY + "\n\nNever use this for refunds.", FIELD_SIG),  # the one that works almost everywhere
}
MINE = None  # your own function (for instructor: your class). Define it above this line and put its name here.
SENT = []  # request bodies


def make(case, kind="function"):
    """Compile real source, so the docstring is whatever your Python version makes of it."""
    if case == "mine":
        return MINE
    doc, (query, limit) = CASES[case]
    doc = doc.replace("\n", "\n    ").replace("\n    \n", "\n\n")
    if kind == "class":
        source = f'class search_orders(BaseModel):\n    """{doc}\n    """\n    query: {query}\n    limit: {limit} = 10\n'
    else:
        source = f'def search_orders(query: {query}, limit: {limit} = 10) -> str:\n    """{doc}\n    """\n    return "[]"\n'
    space = {"Annotated": Annotated, "Field": Field, "BaseModel": BaseModel, "__name__": "demo"}
    exec(source, space)
    return space["search_orders"]


class DummyLLM(BaseHTTPRequestHandler):
    """Notes the request and answers "done", in whichever format the path asks for."""

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SENT.append(body)
        kind = "application/json"
        if self.path.endswith("/responses"):
            reply = {"id": "r", "object": "response", "created_at": 1, "status": "completed", "model": "dummy",
                     "output": [{"type": "message", "id": "m", "role": "assistant", "status": "completed",
                                 "content": [{"type": "output_text", "text": "done", "annotations": []}]}],
                     "tools": [], "tool_choice": "auto", "parallel_tool_calls": False}
        elif "generateContent" in self.path:
            reply = {"candidates": [{"content": {"role": "model", "parts": [{"text": "done"}]}, "finishReason": "STOP"}]}
        elif "/messages" in self.path:
            reply = {"id": "m", "type": "message", "role": "assistant", "model": "dummy", "stop_reason": "end_turn",
                     "content": [{"type": "text", "text": "done"}], "usage": {"input_tokens": 1, "output_tokens": 1}}
        else:
            reply = {"id": "c", "object": "chat.completion", "created": 1, "model": "dummy", "choices": [
                {"index": 0, "message": {"role": "assistant", "content": "done"}, "finish_reason": "stop"}]}
        data = json.dumps(reply)
        if body.get("stream"):
            chunk = {"id": "c", "object": "chat.completion.chunk", "created": 1, "model": "dummy", "choices": [
                {"index": 0, "delta": {"role": "assistant", "content": "done"}, "finish_reason": "stop"}]}
            data, kind = f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n", "text/event-stream"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data.encode())


# One function per framework: hand over the tool the normal way, make one real request.
def anthropic_tool(case, base):
    from anthropic import Anthropic, beta_tool
    client = Anthropic(api_key="dummy", base_url=base)
    client.beta.messages.tool_runner(model="dummy", max_tokens=50, tools=[beta_tool(make(case))],
                                     messages=[{"role": "user", "content": "go"}]).until_done()


def google_genai(case, base):
    from google import genai
    client = genai.Client(api_key="dummy", vertexai=False, http_options={"base_url": base})
    client.models.generate_content(model="dummy", contents="go", config={"tools": [make(case)]})


def instructor_class(case, base):  # instructor takes a class, so the docstring sits on the class
    import instructor
    from openai import OpenAI
    client = instructor.from_openai(OpenAI(base_url=base + "/v1", max_retries=0), mode=instructor.Mode.TOOLS)
    try:
        client.chat.completions.create(model="dummy", response_model=make(case, "class"), max_retries=0,
                                       messages=[{"role": "user", "content": "go"}])
    except Exception:
        if not SENT:  # "done" is not a tool call, so it complains after the request; that's fine
            raise


def chat_model(base):
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model="dummy", base_url=base + "/v1", max_retries=0)


def langchain_plain_bind(case, base):
    chat_model(base).bind_tools([make(case)]).invoke("go")


def langchain_plain_agent(case, base):
    from langchain.agents import create_agent
    create_agent(chat_model(base), tools=[make(case)]).invoke({"messages": [("user", "go")]})


def langchain_tool(case, base):
    from langchain_core.tools import tool
    chat_model(base).bind_tools([tool(make(case))]).invoke("go")


def langchain_tool_parse(case, base):
    from langchain_core.tools import tool
    chat_model(base).bind_tools([tool(parse_docstring=True)(make(case))]).invoke("go")


def livekit_agents(case, base):
    from livekit.agents import inference, llm

    async def go():
        model = inference.LLM("dummy", base_url=base + "/v1", api_key="dummy", api_secret="dummy" * 8)
        chat = llm.ChatContext.empty()
        chat.add_message(role="user", content="go")
        async with model.chat(chat_ctx=chat, tools=[llm.function_tool(make(case))]) as stream:
            async for _ in stream:
                pass
        await model.aclose()
    asyncio.run(go())


def mcp_server(case, base):
    from mcp import Client
    from mcp.server.mcpserver import MCPServer
    server = MCPServer("demo", log_level="ERROR")
    server.tool()(make(case))

    async def go():
        async with Client(server) as client:
            SENT.append((await client.list_tools()).model_dump(mode="json", by_alias=True, exclude_none=True))
    asyncio.run(go())


def openai_agents(case, base):
    from agents import Agent, OpenAIResponsesModel, Runner, function_tool
    from openai import AsyncOpenAI
    model = OpenAIResponsesModel(model="dummy", openai_client=AsyncOpenAI(base_url=base + "/v1", max_retries=0))
    asyncio.run(Runner.run(Agent(name="a", model=model, tools=[function_tool(make(case))]), "go"))


def pydantic_ai(case, base):
    from pydantic_ai import Agent
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    model = OpenAIChatModel("dummy", provider=OpenAIProvider(base_url=base + "/v1", api_key="dummy"))
    asyncio.run(Agent(model, tools=[make(case)]).run("go"))


RUNS = [  # row label, package, function
    ("anthropic beta_tool", "anthropic", anthropic_tool),
    ("google-genai callable", "google-genai", google_genai),
    ("instructor (class)", "instructor", instructor_class),
    ("langchain @tool", "langchain-core", langchain_tool),
    ("langchain @tool(parse_docstring=True)", "langchain-core", langchain_tool_parse),
    ("langchain plain, bind_tools", "langchain-core", langchain_plain_bind),
    ("langchain plain, create_agent", "langchain", langchain_plain_agent),
    ("livekit-agents", "livekit-agents", livekit_agents),
    ("mcp server", "mcp", mcp_server),
    ("openai-agents", "openai-agents", openai_agents),
    ("pydantic-ai", "pydantic-ai-slim", pydantic_ai),
]


def find_tool(node):
    """The tool definition: the first dict that carries the tool's name."""
    if isinstance(node, dict):
        if node.get("name") in ("search_orders", getattr(MINE, "__name__", "search_orders")):
            return node
        node = list(node.values())
    for item in node if isinstance(node, list) else []:
        if found := find_tool(item):
            return found


def capture(run, case, base):
    """-> (tool description, {parameter: description}, whole tool)"""
    SENT.clear()
    run(case, base)
    tool = find_tool(SENT[0].get("tools"))
    if tool is None:
        raise RuntimeError("the tool is not in the request")
    keys = ("parameters", "input_schema", "inputSchema", "parameters_json_schema", "parametersJsonSchema")
    schema = next((tool[k] for k in keys if k in tool), {})
    return tool.get("description") or "", {k: v.get("description") or "" for k, v in schema.get("properties", {}).items()}, tool


def where(case, text, params):
    def spot(name, wanted):
        places = ["param"] * (wanted in params[name]) + ["text"] * (wanted in " ".join(text.split()))
        return "+".join(places) or "GONE"
    if case in ("rule-last", "recipe"):
        return "kept" if "Never use this for refunds." in text else "GONE"
    if case == "both":  # which text sits on the parameter?
        won = {"Field" if FIELD_QUERY in params["query"] else "docstring" if QUERY in params["query"] else "neither"}
        return won.pop() + ("+text" if QUERY in " ".join(text.split()) else "")
    from_field = case in ("annotated", "field")
    a = spot("query", FIELD_QUERY if from_field else QUERY)
    b = spot("limit", FIELD_LIMIT if from_field else LIMIT)
    return a if a == b else f"{a}/{b}"


def main():
    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    only, raw = (sys.argv[1:] + ["", ""])[:2]
    if raw and raw not in CASES and not (raw == "mine" and MINE):
        sys.exit("cases: " + ", ".join(CASES) + ", or mine once you've set MINE")
    server = ThreadingHTTPServer(("127.0.0.1", 0), DummyLLM)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base, errors, used, rows = f"http://127.0.0.1:{server.server_port}", {}, {}, [("", list(CASES))]
    for label, package, run in RUNS:
        if only not in label:
            continue
        try:
            used[package] = version(package)
        except PackageNotFoundError:
            print(f"skipped {label}: {package} is not installed")
            continue
        cells = []
        for case in [raw] if raw else CASES:
            try:
                text, params, tool = capture(run, case, base)
                cells.append("" if raw else where(case, text, params))
                if raw:
                    print(f"== {label}, {package} {used[package]}\n{json.dumps(tool, indent=2, ensure_ascii=False)}")
            except ImportError as e:
                print(f"skipped {label}: {e}")
                cells = []
                break
            except Exception as e:
                cells.append("RAISES")
                errors[f"{label}, {case}"] = f"{type(e).__name__}: {(str(e).splitlines() or [''])[0][:150]}"
        if cells:
            rows.append((label, cells))
    if len(rows) == 1 and not raw:
        sys.exit("nothing to test")
    for part in [] if raw else (slice(0, 6), slice(6, None)):
        widths = [max(map(len, column)) + 2 for column in zip(*(cells[part] for _, cells in rows))]
        print()
        for label, cells in rows:
            print(f"{label:38}" + "".join(c.ljust(w) for c, w in zip(cells[part], widths)).rstrip())
    print()
    for place, error in errors.items():
        print(f"RAISES  {place}: {error}")
    print("Python", sys.version.split()[0], *(f"| {k} {v}" for k, v in used.items()))


if __name__ == "__main__":
    main()

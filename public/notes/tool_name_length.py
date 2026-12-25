#!/usr/bin/env python3
"""tool_name_length.py: what happens to a tool name that gets too long, or has a dot in it?

    python tool_name_length.py

Gives each framework a 40-character server name and a 40-character tool name (or an 81-character tool name where
there is no server), and a tool called admin.orders.list. Prints the name that was really sent, and checks that
the call comes back to the tool. Needs duplicate_tool_table.py in the same folder. Local dummies only, no API key.
"""
import asyncio, logging, sys, threading
from http.server import ThreadingHTTPServer
from importlib.metadata import version

import duplicate_tool_table as t

SERVER, TOOL = "analytics_warehouse_production_eu_west_1", "export_customer_orders_with_line_items_v"
LONG, DOT = f"{SERVER}_{TOOL}", "admin.orders.list"


def tool(name, ran):
    def f(order_id: str) -> str:
        ran.append(name)
        return "ok"
    f.__name__, f.__doc__ = name, "Made up."
    return f


def anthropic_sdk(name, base, ran):
    from anthropic import Anthropic, beta_tool
    Anthropic(api_key="dummy", base_url=base).beta.messages.tool_runner(
        model="dummy", max_tokens=50, tools=[beta_tool(tool(name, ran))], messages=[{"role": "user", "content": "go"}]).until_done()


def google_genai(name, base, ran):
    from google import genai
    client = genai.Client(api_key="dummy", vertexai=False, http_options={"base_url": base})
    client.models.generate_content(model="dummy", contents="go", config={"tools": [tool(name, ran)]})


def langchain(name, base, ran):
    from langchain.agents import create_agent
    from langchain_core.tools import StructuredTool
    f = StructuredTool.from_function(tool(name, ran), name=name)
    create_agent(t.chat_model(base), tools=[f]).invoke({"messages": [("user", "go")]})


def litellm_to(model, path):
    """LiteLLM doesn't run tools, so this checks that the answer has the name you gave it."""
    def run(name, base, ran):
        import litellm
        r = litellm.completion(model=model, api_base=base + path, api_key="dummy", messages=[{"role": "user", "content": "go"}], max_tokens=50,
                               tools=[{"type": "function", "function": {"name": name, "parameters": {"type": "object", "properties": {}}}}])
        ran += [name for call in r.choices[0].message.tool_calls or [] if call.function.name == name]
    return run


def openai_agents(name, base, ran):
    from agents import Agent, Runner, function_tool
    asyncio.run(Runner.run(Agent(name="a", model=t.agents_model(base), tools=[function_tool(tool(name, ran), name_override=name)]), "go"))


def pydantic_ai(name, base, ran):
    from pydantic_ai import Agent, Tool
    asyncio.run(Agent(t.pydantic_model(base), tools=[Tool(tool(name, ran), name=name)]).run("go"))


def pydantic_prefixed(name, base, ran):
    from pydantic_ai import Agent, FunctionToolset, Tool
    prefix, name = (SERVER, TOOL) if name == LONG else ("shop", name)
    asyncio.run(Agent(t.pydantic_model(base), toolsets=[FunctionToolset([Tool(tool(name, ran), name=name)]).prefixed(prefix)]).run("go"))


def openai_agents_prefixed(name, base, ran):
    from agents import Agent, Runner
    from agents.mcp import MCPServerStreamableHttp
    from mcp.server.mcpserver import MCPServer
    prefix, name = (SERVER, TOOL) if name == LONG else ("shop", name)
    app = MCPServer("x", log_level="ERROR")
    app.add_tool(tool(name, ran), name=name)

    async def go(url):
        async with MCPServerStreamableHttp(name=prefix, params={"url": url}) as s:
            await Runner.run(Agent(name="a", model=t.agents_model(base), mcp_servers=[s],
                                   mcp_config={"include_server_in_tool_names": True}), "go")
    with t.serve(app) as url:
        asyncio.run(go(url))


def names(node):
    if isinstance(node, dict):
        if isinstance(node.get("name"), str) and ("parameters" in node or "input_schema" in node or "parametersJsonSchema" in node
                                                  or "description" in node):
            return [node["name"]]
        node = list(node.values())
    return [x for item in (node if isinstance(node, list) else []) for x in names(item)]


class Echo(t.DummyLLM):
    """The dummy model calls whatever name it was offered."""
    def do_POST(self):
        import json
        read = self.rfile.read
        def peek(n):
            raw = read(n)
            if not t.SENT:
                t.NAME = (names(json.loads(raw).get("tools")) or ["?"])[0]
            return raw
        self.rfile.read = peek
        super().do_POST()


def main():
    logging.disable(logging.CRITICAL)
    llm = ThreadingHTTPServer(("127.0.0.1", 0), Echo)
    threading.Thread(target=llm.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{llm.server_port}"
    for label, package, run in [
            ("Anthropic SDK, tool_runner", "anthropic", anthropic_sdk), ("google-genai", "google-genai", google_genai),
            ("LangChain create_agent", "langchain", langchain), ("LiteLLM completion, to OpenAI", "litellm", litellm_to("openai/dummy", "/v1")),
            ("LiteLLM completion, to Anthropic", "litellm", litellm_to("anthropic/dummy", "")),
            ("OpenAI Agents, own function", "openai-agents", openai_agents), ("OpenAI Agents, MCP + server name", "openai-agents", openai_agents_prefixed),
            ("Pydantic AI, own function", "pydantic-ai-slim", pydantic_ai), ("Pydantic AI, .prefixed()", "pydantic-ai-slim", pydantic_prefixed)]:
        print(f"\n{label}, {package} {version(package)}")
        for name in (LONG, DOT):
            t.SENT.clear()
            ran = []
            try:
                run(name, base, ran)
                print(f"  {len(t.NAME):3} characters  {'ran' if ran else 'DID NOT RUN'}  {t.NAME}")
            except Exception as e:
                print(f"  {type(e).__name__}: {str(e)[:200]}")


if __name__ == "__main__":
    main()

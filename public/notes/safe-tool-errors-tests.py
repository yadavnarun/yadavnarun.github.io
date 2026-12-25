#!/usr/bin/env python3
"""Tests for safe_tool_errors.py. Put it next to safe_tool_errors.py and tool-error-text.py, then:

    python safe-tool-errors-tests.py

The first class needs nothing. The second runs the wrapped tool in every agent framework you have
installed, against the fake model from tool-error-text.py on 127.0.0.1. All data is made up.
"""
import asyncio, http.server, importlib.util, inspect, json, logging, pathlib, threading, unittest

from safe_tool_errors import SIGNALS, ToolProblem, openai_errors, safe_tool

spec = importlib.util.spec_from_file_location("tool_error_text", pathlib.Path(__file__).with_name("tool-error-text.py"))
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)
logging.disable(logging.NOTSET)
logging.getLogger().handlers = [logging.NullHandler()]
SECRET, CRASH = bench.SECRET, bench.CRASH


class Shown(Exception):
    pass


class Wrapper(unittest.TestCase):
    def fail_with(self, exc, **kw):
        @safe_tool(**kw)
        def get_order(order_id: int) -> str:
            raise exc
        try:
            get_order(17)
        except Exception as e:
            return e

    def test_crash_is_hidden_from_the_model_and_kept_in_the_log(self):
        with self.assertLogs("tool_errors", "ERROR") as logs:
            e = self.fail_with(RuntimeError(CRASH), error=Shown)
        self.assertIs(type(e), Shown)
        self.assertNotIn(SECRET, str(e))
        self.assertIsNone(e.__context__)
        self.assertIsNone(e.__cause__)
        body = json.loads(str(e))["error"]
        self.assertEqual((body["code"], body["retry"]), ("internal", "no"))
        self.assertIn(CRASH, logs.output[0])
        self.assertIn(body["ref"], logs.output[0])

    def test_your_own_problem_goes_through_word_for_word(self):
        with self.assertNoLogs("tool_errors"):
            e = self.fail_with(ToolProblem("order_not_found", "There is no order 17.", "Ask for the number.", "after_fix"), error=Shown)
        self.assertEqual(json.loads(str(e)), {"error": {"code": "order_not_found", "message": "There is no order 17.",
                                                        "fix": "Ask for the number.", "retry": "after_fix"}})

    def test_a_write_says_it_may_have_gone_through(self):
        with self.assertLogs("tool_errors"):
            self.assertIn("may have gone through", str(self.fail_with(TimeoutError(), writes=True)))

    def test_framework_signals_are_not_swallowed(self):
        for name in SIGNALS:
            parent = type(name, (Exception,), {})
            exc = type("Child", (parent,), {})("signal")
            self.assertIs(self.fail_with(exc, error=Shown), exc)
        mine = Shown("already for the model")
        self.assertIs(self.fail_with(mine, error=Shown), mine)

    def test_async_and_signature(self):
        @safe_tool(error=Shown)
        async def get_order(order_id: int) -> str:
            """Look up."""
            raise RuntimeError(CRASH)
        self.assertTrue(inspect.iscoroutinefunction(get_order))
        self.assertEqual((list(inspect.signature(get_order).parameters), get_order.__doc__), (["order_id"], "Look up."))
        with self.assertLogs("tool_errors"), self.assertRaises(Shown) as c:
            asyncio.run(get_order(1))
        self.assertNotIn(SECRET, str(c.exception))

    def test_retry_word_is_checked(self):
        with self.assertRaises(ValueError):
            ToolProblem("x", "y", "z", retry="maybe")


# ---- the same tool inside each framework. `tool` is already wrapped with the right exception.
def lc_tool(tool):
    from langchain_core.tools import StructuredTool
    return StructuredTool.from_function(tool, handle_tool_error=True)


def errors():
    from importlib import import_module
    return {"Anthropic SDK tool runner": lambda: import_module("anthropic.lib.tools").ToolError,
            "Google Gen AI SDK": lambda: None,
            "LangChain create_agent": lambda: import_module("langchain_core.tools").ToolException,
            "LangGraph ToolNode": lambda: import_module("langchain_core.tools").ToolException,
            "LiveKit Agents": lambda: import_module("livekit.agents").ToolError,
            "MCP Python SDK server": lambda: import_module("mcp.server.mcpserver.exceptions").ToolError,
            "OpenAI Agents SDK": lambda: None,
            "Pydantic AI": lambda: import_module("pydantic_ai").ToolFailed}


async def openai_agents(url):
    from agents import Agent, OpenAIChatCompletionsModel, RunConfig, Runner, function_tool
    from openai import AsyncOpenAI
    tools = [function_tool(bench.get_order)]
    model = OpenAIChatCompletionsModel(model="fake", openai_client=AsyncOpenAI(base_url=url, max_retries=0))
    config = RunConfig(tool_not_found_behavior="return_error_to_model", tool_error_formatter=openai_errors(tools))
    return (await Runner.run(Agent(name="a", model=model, tools=tools), "go", run_config=config)).final_output


class InFrameworks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), bench.FakeModel)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url, cls.plain = f"http://127.0.0.1:{cls.server.server_port}", bench.get_order

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        bench.get_order = cls.plain

    def each(self, case, make):
        """Yields (framework, what the model got) with make(error class) as the tool."""
        for name, (run, packages, _) in bench.FRAMEWORKS.items():
            if not bench.versions(packages):
                continue
            with self.subTest(name):
                bench.get_order = make(errors()[name]())
                if name.startswith("Lang"):
                    bench.get_order = lc_tool(bench.get_order)
                result = asyncio.run(bench.once(openai_agents if name.startswith("OpenAI") else run, self.url, case))
                self.assertIsNone(result["died"])
                yield name, result

    def test_crash(self):
        for case in ("tool crashes", "bad row inside tool"):
            for name, r in self.each(case, lambda error: safe_tool(error=error)(type(self).plain)):
                print(f"{name}, {case}: {r['text']}")
                self.assertNotIn(SECRET, r["text"])
                self.assertIn("failed on our side", r["text"])
                self.assertIn(r["flag"], (None, True))

    def test_your_own_text(self):
        def make(error):
            def get_order(order_id: int) -> str:
                """Look up one order.

                Args:
                    order_id: The order number.
                """
                raise ToolProblem("order_not_found", "There is no order 17.", "Ask for the number again.", "after_fix")
            return safe_tool(error=error)(get_order)
        for name, r in self.each("good call", make):
            self.assertIn("There is no order 17.", r["text"], name)

    def test_openai_unknown_tool_and_bad_arguments(self):
        if not bench.versions(["openai-agents"]):
            self.skipTest("openai-agents is not installed")
        bench.get_order = safe_tool()(type(self).plain)
        for case, word in (("unknown tool", "Use one of: get_order."), ("wrong type", "order_id (integer, required)"),
                           ("missing argument", "order_id (integer, required)"), ("broken JSON", "order_id (integer, required)")):
            r = asyncio.run(bench.once(openai_agents, self.url, case))
            print(f"OpenAI Agents SDK, {case}: {r['text']}")
            self.assertIsNone(r["died"])
            self.assertIn(word, r["text"])

    def test_the_signal_names_are_real(self):
        from importlib import import_module
        for package, module, names in (("langgraph", "langgraph.errors", ["GraphBubbleUp"]),
                                       ("pydantic-ai-slim", "pydantic_ai", ["ApprovalRequired", "CallDeferred", "ModelRetry", "ToolFailed"]),
                                       ("livekit-agents", "livekit.agents", ["StopResponse"]), ("mcp", "mcp", ["MCPError"])):
            if bench.versions([package]):
                for name in names:
                    self.assertTrue(issubclass(getattr(import_module(module), name), Exception), name)

    def test_langgraph_interrupt_still_pauses(self):
        if not bench.versions(["langchain", "langgraph"]):
            self.skipTest("langchain is not installed")
        from langchain.agents import create_agent
        from langchain_openai import ChatOpenAI
        from langgraph.checkpoint.memory import InMemorySaver
        from langgraph.types import interrupt

        def get_order(order_id: int) -> str:
            """Look up one order."""
            return interrupt("may I?")
        bench.FakeModel.requests, bench.FakeModel.call, bench.FakeModel.bad_calls = [], ("get_order", '{"order_id": 17}'), 1
        model = ChatOpenAI(model="fake", base_url=self.url, max_retries=0, use_responses_api=False)
        agent = create_agent(model, tools=[safe_tool()(get_order)], checkpointer=InMemorySaver())
        out = agent.invoke({"messages": [("user", "go")]}, {"configurable": {"thread_id": "1"}})
        self.assertEqual(out["__interrupt__"][0].value, "may I?")


if __name__ == "__main__":
    unittest.main(verbosity=1)

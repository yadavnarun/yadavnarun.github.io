#!/usr/bin/env python3
"""Tests for unstringify.py. Put it next to unstringify.py and stringified-args.py, then: python unstringify-tests.py

HITS must be repaired, LOOKALIKES must come back untouched. The last class runs the hooks in the libraries you have
installed, with the fake model from stringified-args.py on 127.0.0.1. All data is made up.
"""
import asyncio, contextlib, copy, http.server, importlib.util, io, json, pathlib, threading, unittest

from unstringify import MAX_CHARS, _log, langchain_middleware, mcp_middleware, openai_agents_tool, pydantic_ai_capability, unstringify

STR, INT, NULL = {"type": "string"}, {"type": "integer"}, {"type": "null"}
TAGS, COUNTS = {"type": "array", "items": STR}, {"type": "object", "additionalProperties": INT}
ADDRESS = {"type": "object", "properties": {"city": STR, "zip": STR}, "required": ["city", "zip"]}
L, O, A = '["red", "blue"]', '{"a": 1}', '{"city": "Springfield", "zip": "01101"}'
DEFS = {"Address": ADDRESS, "Tags": TAGS, "Node": {"type": "object", "properties": {"kids": {"type": "array", "items": {"$ref": "#/$defs/Node"}}}},
        "Loop": {"$ref": "#/$defs/Loop"},
        "Ping": {"anyOf": [{"$ref": "#/$defs/Pong"}, STR]}, "Pong": {"anyOf": [{"$ref": "#/$defs/Ping"}, TAGS]}}

HITS = [        # (what, schema, sent, wanted)
    ("list", TAGS, L, ["red", "blue"]),
    ("list with spaces and a newline", TAGS, f"  {L}\n", ["red", "blue"]),
    ("empty list", TAGS, "[]", []),
    ("list of lists", {"type": "array", "items": TAGS}, "[[\"a\"], []]", [["a"], []]),
    ("object", COUNTS, O, {"a": 1}),
    ("object behind a $ref", {"$ref": "#/$defs/Address"}, A, json.loads(A)),
    ("list or null", {"anyOf": [TAGS, NULL]}, L, ["red", "blue"]),
    ("type as a list", {"type": ["array", "null"]}, L, ["red", "blue"]),
    ("oneOf with a $ref", {"oneOf": [{"$ref": "#/$defs/Address"}, NULL]}, A, json.loads(A)),
    ("allOf with a $ref", {"allOf": [{"$ref": "#/$defs/Tags"}], "description": "x"}, L, ["red", "blue"]),
    ("list or object", {"anyOf": [TAGS, COUNTS]}, O, {"a": 1}),
    ("encoded twice", TAGS, json.dumps(L), ["red", "blue"]),
    ("list inside a real object", {"type": "object", "properties": {"tags": TAGS}}, {"tags": L}, {"tags": ["red", "blue"]}),
    ("list inside a text object", {"type": "object", "properties": {"tags": TAGS}}, json.dumps({"tags": L}), {"tags": ["red", "blue"]}),
    ("objects inside a real list", {"type": "array", "items": {"$ref": "#/$defs/Address"}}, [A, json.loads(A)], [json.loads(A)] * 2),
    ("second item of a tuple", {"type": "array", "prefixItems": [STR, TAGS]}, [L, L], [L, ["red", "blue"]]),
    ("values of a dict", {"type": "object", "additionalProperties": TAGS}, {"x": L}, {"x": ["red", "blue"]}),
    ("recursive schema", {"$ref": "#/$defs/Node"}, '{"kids": [{"kids": "[]"}]}', {"kids": [{"kids": []}]}),
    ("integer", INT, "3", 3),
    ("integer for a number", {"type": "number"}, "3", 3),
    ("number", {"type": "number"}, "2.5", 2.5),
    ("false", {"type": "boolean"}, "false", False),
    ("null for a list or null", {"anyOf": [TAGS, NULL]}, "null", None),
    ("a 19-digit integer keeps its digits", INT, "1915883588174806058", 1915883588174806058),
    ("enum of numbers", {"enum": [1, 2]}, "2", 2),
    ("type in capitals, as Gemini writes it", {"type": "ARRAY", "items": {"type": "STRING"}}, L, ["red", "blue"]),
]
LOOKALIKES = [  # (what, schema, sent)
    ("a string that looks like a list", STR, L),
    ("string or null, text null", {"anyOf": [STR, NULL]}, "null"),
    ("string or list", {"anyOf": [STR, TAGS]}, L),
    ("string or object, second in the union", {"oneOf": [COUNTS, STR]}, O),
    ("type list with string", {"type": ["array", "string"]}, L),
    ("no type at all", {}, L),
    ("only a description", {"description": "a list of tags"}, L),
    ("schema true", True, L),
    ("a $ref that leads nowhere", {"$ref": "#/$defs/Missing"}, L),
    ("a $ref to another document", {"$ref": "https://example.com/tags.json"}, L),
    ("a $ref to itself", {"$ref": "#/$defs/Loop"}, L),
    ("two types that refer to each other, one allows a string", {"type": "object", "properties": {
        "x": {"$ref": "#/$defs/Ping"}, "y": {"$ref": "#/$defs/Pong"}}}, {"x": "[]", "y": "[]"}),
    ("JSON kept as text on purpose", {"type": "string", "contentMediaType": "application/json"}, O),
    ("a date string", {"type": "string", "format": "date"}, "2026-12-25"),
    ("enum with a string", {"enum": ["[]", 1]}, "[]"),
    ("strings inside a list stay strings", TAGS, ["[1]", "3", "null", "true"]),
    ("a zip code inside an object", ADDRESS, {"city": "null", "zip": "01101"}),
    ("a field the schema doesn't know", ADDRESS, {"city": "x", "zip": "y", "note": L}),
    ("plain word for a list", TAGS, "red"),
    ("comma separated", TAGS, "red, blue"),
    ("Python quotes", TAGS, "['red', 'blue']"),
    ("cut off", TAGS, '["red", "bl'),
    ("trailing comma", TAGS, '["red",]'),
    ("text after the JSON", TAGS, L + " please"),
    ("Markdown fence", TAGS, f"```json\n{L}\n```"),
    ("empty text", TAGS, ""),
    ("object where a list belongs", TAGS, O),
    ("list where an object belongs", COUNTS, L),
    ("null for a list that can't be null", TAGS, "null"),
    ("duplicate keys", COUNTS, '{"a": 1, "a": 2}'),
    ("encoded three times", TAGS, json.dumps(json.dumps(L))),
    ("leading zeros", INT, "0042"),
    ("a float for an integer", INT, "3.5"),
    ("thousands separator", INT, "1,000"),
    ("yes for a boolean", {"type": "boolean"}, "yes"),
    ("1 for a boolean", {"type": "boolean"}, "1"),
    ("Python True", {"type": "boolean"}, "True"),
    ("NaN", {"type": "number"}, "NaN"),
    ("a number too big for a float", {"type": "number"}, "1e999"),
    ("the same inside an object", {"type": "object"}, '{"a": 1e999}'),
    ("two objects it could be", {"anyOf": [{"type": "object", "properties": {"x": TAGS}}, {"type": "object", "properties": {"x": STR}}]}, {"x": L}),
    ("allOf where only one part allows a string", {"allOf": [{"type": "object", "properties": {"x": TAGS}}, {"type": "object"}]}, {"x": L}),
    ("too long", TAGS, "[" + " " * MAX_CHARS + "]"),
    ("nested too deep for the parser", {"type": "array"}, "[" * 100_000 + "]" * 100_000),
    ("already a list", TAGS, ["red"]),
]


def call(schema, sent):
    return unstringify({"v": sent}, {"type": "object", "properties": {"v": schema}, "$defs": DEFS})


class Function(unittest.TestCase):
    def test_hits(self):
        for what, schema, sent, wanted in HITS:
            with self.subTest(what):
                before = copy.deepcopy(sent)
                args, repaired = call(schema, sent)
                self.assertEqual((args["v"], type(args["v"])), (wanted, type(wanted)))
                self.assertTrue(repaired)
                self.assertEqual(sent, before)
                self.assertEqual(call(schema, args["v"]), (args, []))       # a second run finds nothing

    def test_lookalikes(self):
        for what, schema, sent in LOOKALIKES:
            with self.subTest(what):
                self.assertEqual(call(schema, sent), ({"v": sent}, []))

    def test_paths_without_values(self):
        schema = {"type": "object", "properties": {"rows": {"type": "array", "items": ADDRESS}, "tags": TAGS}}
        self.assertEqual(unstringify({"rows": [A], "tags": L}, schema)[1], [("$.rows[0]", "object"), ("$.tags", "array")])

    def test_log_stays_off_stdout(self):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            _log("save", [("$.tags", "array")])
        self.assertEqual((out.getvalue(), err.getvalue()), ("", "repaired save [('$.tags', 'array')]\n"))

    def test_schema_that_branches_a_lot_is_fast(self):
        defs = {f"n{i}": {"anyOf": [{"$ref": f"#/$defs/n{i + 1}"}] * 2} for i in range(60)} | {"n60": TAGS}
        args, _ = unstringify({"v": L}, {"type": "object", "properties": {"v": {"$ref": "#/$defs/n0"}}, "$defs": defs})
        self.assertEqual(args["v"], ["red", "blue"])


class Hooks(unittest.TestCase):
    """The same bad call with and without the hook, in the real library."""
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("bench", pathlib.Path(__file__).with_name("stringified-args.py"))
        cls.b = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.b)
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cls.b.FakeModel)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def run_hook(self, module, run):
        if not importlib.util.find_spec(module):
            self.skipTest(f"{module} isn't installed")
        b = self.b
        cases = {"list": (["red", "blue"], 1), "list inside a model": (b.Order(tags=["red", "blue"]), 1),
                 "models inside a list": ([b.Address(city="Springfield", zip="01101")], 1),
                 "list, encoded twice": (["red", "blue"], 1), "null for list or None": (None, 1),
                 "str": (b.LIST, 0), "list, Python quotes": (b.NOTHING, 0)}
        for case, (wanted, logged) in cases.items():
            with self.subTest(case):
                hint, sent, _ = b.CASES[case]
                b.got, b.FakeModel.requests, b.FakeModel.args, log = b.NOTHING, [], {"name": "x", "value": sent}, []
                asyncio.run(run(b.make_tool(hint), lambda name, repaired: log.append((name, repaired))))
                self.assertEqual(b.got, wanted)
                self.assertEqual(len(log), logged)

    def test_mcp(self):
        async def run(tool, log):
            from mcp import Client
            from mcp.server.mcpserver import MCPServer
            server = MCPServer("test")
            server.tool()(tool)
            server.middleware.append(mcp_middleware(server, log))
            async with Client(server) as client:
                await client.call_tool("save", self.b.FakeModel.args)
        self.run_hook("mcp", run)

    def test_langchain(self):
        async def run(tool, log):
            from langchain.agents import create_agent
            from langchain_openai import ChatOpenAI
            model = ChatOpenAI(model="fake", base_url=self.url, max_retries=0, use_responses_api=False)
            await create_agent(model, tools=[tool], middleware=[langchain_middleware(log)]).ainvoke({"messages": [("user", "go")]})
        self.run_hook("langchain", run)

    def test_openai_agents(self):
        async def run(tool, log):
            from agents import Agent, OpenAIChatCompletionsModel, Runner, function_tool
            from openai import AsyncOpenAI
            model = OpenAIChatCompletionsModel(model="fake", openai_client=AsyncOpenAI(base_url=self.url, max_retries=0))
            await Runner.run(Agent(name="a", model=model, tools=[openai_agents_tool(function_tool(tool), log)]), "go")
        self.run_hook("agents", run)

    def test_pydantic_ai(self):
        async def run(tool, log):
            from openai import AsyncOpenAI
            from pydantic_ai import Agent
            from pydantic_ai.models.openai import OpenAIChatModel
            from pydantic_ai.providers.openai import OpenAIProvider
            model = OpenAIChatModel("fake", provider=OpenAIProvider(openai_client=AsyncOpenAI(base_url=self.url, max_retries=0)))
            await Agent(model, tools=[tool], capabilities=[pydantic_ai_capability(log)]).run("go")
        self.run_hook("pydantic_ai", run)


if __name__ == "__main__":
    print(f"{len(HITS)} hits, {len(LOOKALIKES)} lookalikes")
    unittest.main()

"""unstringify.py: the model sent '["red", "blue"]' where the tool wants a list. Turn it back, or leave it alone.

    from unstringify import unstringify
    args, repaired = unstringify(args, schema)      # schema: the tool's JSON schema (inputSchema, parameters)

A text is replaced only if all of these hold. Otherwise it stays, and your normal validation reports it.
  1. The schema at that spot can't accept a string. No type in the schema means a string is fine: hands off.
  2. The whole text is valid JSON, encoded once or twice. No guessing, no Python quotes, no duplicate keys.
  3. The result has a type the schema asks for.
It also looks inside objects and lists. Validate afterwards, this doesn't do that. `args` isn't changed in place.
Log `repaired`: it's a list of (path, type), without the values.

Standard library only, Python 3.10+. Hooks for MCP Python SDK 2.x, LangChain 1.x, OpenAI Agents and Pydantic AI below.
"""
import dataclasses, json, math, sys

MAX_CHARS = 200_000            # longer texts are left alone
MAX_DEPTH = 40
ALL = frozenset({"string", "number", "integer", "boolean", "object", "array", "null"})


def kind(value):
    for types, name in ((bool, "boolean"), (int, "integer"), (float, "number"), (str, "string"), (dict, "object"), (list, "array")):
        if isinstance(value, types):
            return name
    return "null" if value is None else "other"


def _object(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("duplicate key")
    return out


def _constant(name):
    raise ValueError(name)     # NaN and Infinity aren't JSON


def _float(text):
    value = float(text)
    if math.isinf(value):      # 1e999 is valid JSON, but Python would make it infinity
        raise ValueError(text)
    return value


def _parse(text):
    """The value in the text, or the text itself if it isn't clean JSON."""
    value = text
    for _ in range(2):
        try:
            value = json.loads(value, object_pairs_hook=_object, parse_constant=_constant, parse_float=_float)
        except (ValueError, RecursionError):
            return text
        if not isinstance(value, str):
            return value
    return text


class _Schema:
    def __init__(self, root):
        self.root, self.kinds_seen, self.shapes_seen = root, {}, {}

    def target(self, ref):
        node = self.root
        if not isinstance(ref, str) or not ref.startswith("#"):
            return True        # not in this document, so it may allow anything
        for part in ref[1:].split("/")[1:]:
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(node, dict) or part not in node:
                return True
            node = node[part]
        return node

    def kinds(self, schema):
        """Every JSON type this schema might accept. Keywords it doesn't know can only forbid more, never allow more."""
        if not isinstance(schema, dict):
            return ALL
        if id(schema) in self.kinds_seen:
            return self.kinds_seen[id(schema)]
        self.kinds_seen[id(schema)] = ALL          # a schema that refers to itself
        out = ALL
        if "$ref" in schema:
            out &= self.kinds(self.target(schema["$ref"]))
        if "type" in schema:
            names = {str(n).lower() for n in (schema["type"] if isinstance(schema["type"], list) else [schema["type"]])}
            out &= names | ({"integer"} if "number" in names else set())
        if "enum" in schema:
            out &= {kind(v) for v in schema["enum"]}
        if "const" in schema:
            out &= {kind(schema["const"])}
        for word in ("anyOf", "oneOf"):
            if word in schema:
                out &= frozenset().union(*(self.kinds(s) for s in schema[word]))
        for part in schema.get("allOf", ()):
            out &= self.kinds(part)
        self.kinds_seen[id(schema)] = out
        return out

    def shapes(self, schema, wanted):
        """The plain schemas behind $ref and unions that describe an object (or an array)."""
        if not isinstance(schema, dict) or wanted not in self.kinds(schema):
            return []
        key = (id(schema), wanted)
        if key not in self.shapes_seen:
            self.shapes_seen[key] = []
            inner = [self.target(schema["$ref"])] if "$ref" in schema else []
            for word in ("anyOf", "oneOf", "allOf"):
                inner += schema.get(word, [])
            found = [shape for s in inner for shape in self.shapes(s, wanted)][:2]
            self.shapes_seen[key] = found if inner else [schema]
        return self.shapes_seen[key]


def unstringify(args, schema):
    """Returns (new args, [(path, type it became), ...])."""
    book, repaired = _Schema(schema), []

    def walk(value, schema, path, depth):
        if isinstance(value, str):
            allowed = book.kinds(schema)
            if "string" in allowed or len(value) > MAX_CHARS:
                return value
            new = _parse(value)
            if new is value or kind(new) not in allowed:
                return value
            repaired.append((path, kind(new)))
            value = new
        if depth > MAX_DEPTH or not isinstance(value, (dict, list)):
            return value
        shapes = book.shapes(schema, kind(value))
        if len(shapes) != 1:   # two possible objects: don't guess which one was meant
            return value
        shape = shapes[0]
        if isinstance(value, dict):
            known, rest = shape.get("properties", {}), shape.get("additionalProperties", True)
            if "patternProperties" in shape:
                rest = True
            return {k: walk(v, known.get(k, rest), f"{path}.{k}", depth + 1) for k, v in value.items()}
        first, rest = shape.get("prefixItems", []), shape.get("items", True)
        return [walk(v, first[i] if i < len(first) else rest, f"{path}[{i}]", depth + 1) for i, v in enumerate(value)]

    return walk(args, schema, "$", 0), repaired


# ---- hooks. Each takes log(tool name, repaired), called only when something was repaired.
def _log(name, repaired):
    print("repaired", name, repaired, file=sys.stderr)     # not stdout: an MCP stdio server talks JSON-RPC there


def mcp_middleware(server, log=_log):
    """server = MCPServer("shop"); server.middleware.append(mcp_middleware(server)), MCP Python SDK 2.x"""
    async def middleware(ctx, call_next):
        if ctx.method == "tools/call" and isinstance((ctx.params or {}).get("arguments"), dict):
            name = ctx.params.get("name")
            tool = next((t for t in await server.list_tools() if t.name == name), None)
            if tool:
                args, repaired = unstringify(ctx.params["arguments"], tool.input_schema)
                if repaired:
                    log(name, repaired)
                    ctx = dataclasses.replace(ctx, params={**ctx.params, "arguments": args})
        return await call_next(ctx)
    return middleware


def langchain_middleware(log=_log):
    """create_agent(model, tools, middleware=[langchain_middleware()])"""
    from langchain.agents.middleware import AgentMiddleware

    def fix(request):
        if request.tool is None:
            return request
        schema = request.tool.tool_call_schema
        schema = schema if isinstance(schema, dict) else schema.model_json_schema()
        args, repaired = unstringify(request.tool_call["args"], schema)
        if not repaired:
            return request
        log(request.tool.name, repaired)
        return request.override(tool_call={**request.tool_call, "args": args})

    class Unstringify(AgentMiddleware):
        def wrap_tool_call(self, request, handler):
            return handler(fix(request))

        async def awrap_tool_call(self, request, handler):
            return await handler(fix(request))
    return Unstringify()


def openai_agents_tool(tool, log=_log):
    """Agent(tools=[openai_agents_tool(my_tool)]), for a function_tool"""
    inner = tool.on_invoke_tool

    async def invoke(ctx, text):
        try:
            args, repaired = unstringify(json.loads(text), tool.params_json_schema)
        except ValueError:
            repaired = []
        if repaired:
            log(tool.name, repaired)
            text = json.dumps(args)
        return await inner(ctx, text)
    return dataclasses.replace(tool, on_invoke_tool=invoke)


def pydantic_ai_capability(log=_log):
    """Agent(model, tools=[...], capabilities=[pydantic_ai_capability()])"""
    from pydantic_ai.capabilities import AbstractCapability

    class Unstringify(AbstractCapability):
        async def before_tool_validate(self, ctx, *, call, tool_def, args):
            try:
                data = json.loads(args) if isinstance(args, str) else args
            except ValueError:
                return args
            new, repaired = unstringify(data, tool_def.parameters_json_schema)
            if not repaired:
                return args
            log(tool_def.name, repaired)
            return new
    return Unstringify()

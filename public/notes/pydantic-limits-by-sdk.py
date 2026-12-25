"""Do the limits in your Pydantic model reach the provider? Checks every LLM library you have installed.

  python pydantic-limits-by-sdk.py                           # built-in example model
  python pydantic-limits-by-sdk.py mymodels.py:Order         # your own model
  python pydantic-limits-by-sdk.py mymodels.py:Order --only anthropic --schema
  python pydantic-limits-by-sdk.py --reply '{"quantity": 99, ...}'   # what happens to a bad answer

For every limit (gt, ge, lt, le, multiple_of, pattern, lengths, Literal, formats) it prints one word:

  sent      the keyword is in the request, in the place it belongs
  moved     the keyword is gone, its value is now text in the field's description
  dropped   the keyword is gone and nothing replaced it
  rejected  the library raised an error before sending anything
  blocked   not sent, because something else about the same field was rejected (see the error)

If a library refuses the whole model, the script tries each field on its own. "sent alone" means the
field went through that way, but your full model doesn't go out until the rejected ones are changed.

It starts a fake provider on 127.0.0.1 and gives each library a dummy key and that address. No real
API is called, and connections and lookups for any other address are blocked. It shows what is sent.
It can't show what a real provider enforces. Needs pydantic 2 and at least one of: anthropic,
google-genai, instructor, langchain-anthropic, langchain-openai, litellm, openai, pydantic-ai.
"""
import argparse, importlib.util, json, logging, os, re, socket, sys, threading, warnings
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Literal

from pydantic import BaseModel, Field, create_model

os.environ.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false", PYDANTIC_AI_NO_BANNER="1",
                  LITELLM_LOCAL_MODEL_COST_MAP="True", LITELLM_LOCAL_ANTHROPIC_BETA_HEADERS="true", NO_PROXY="*")
logging.disable(logging.CRITICAL)
LOCAL = ("127.0.0.1", "::1", "localhost", b"127.0.0.1", b"localhost", None)


def local_only(real, host_of):
    def guarded(*args, **kwargs):
        if host_of(args) not in LOCAL:
            raise OSError(f"blocked: {host_of(args)}")
        return real(*args, **kwargs)
    return guarded


for name in ("connect", "connect_ex"):
    setattr(socket.socket, name, local_only(
        getattr(socket.socket, name), lambda a: None if a[0].family == socket.AF_UNIX else a[1][0]))
socket.getaddrinfo = local_only(socket.getaddrinfo, lambda a: a[0])


class Order(BaseModel):
    price: float = Field(gt=0, lt=1000)
    quantity: int = Field(ge=1, le=12)
    pack_size: int = Field(multiple_of=5)
    sku: str = Field(pattern=r"^[A-Z]{3}-\d{4}$")
    note: str = Field(min_length=3, max_length=40)
    tags: list[str] = Field(min_length=2, max_length=4)
    status: Literal["paid", "open"]
    kind: Literal["order"]
    due: date


# ---------- the fake provider ----------
SEEN, REPLY = [], {}


def answer(path, body):
    text, tools = json.dumps(REPLY), body.get("tools")
    usage = {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}
    if "interactions" in path:
        return {"id": "i1", "status": "completed", "steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}]}
    if "generateContent" in path:
        part = {"functionCall": {"name": tools[0]["functionDeclarations"][0]["name"], "args": REPLY}} if tools else {"text": text}
        return {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2}}
    if path.endswith("/messages"):
        block = {"type": "tool_use", "id": "toolu_1", "name": tools[0]["name"], "input": REPLY} if tools else {"type": "text", "text": text}
        return {"id": "msg_1", "type": "message", "role": "assistant", "model": body["model"], "content": [block],
                "stop_reason": "tool_use" if tools else "end_turn", "stop_sequence": None, "usage": usage}
    if path.endswith("/responses"):
        item = {"type": "message", "id": "m1", "role": "assistant", "status": "completed",
                "content": [{"type": "output_text", "text": text, "annotations": []}]}
        return {"id": "r1", "object": "response", "created_at": 1, "model": body["model"], "status": "completed",
                "output": [item], "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
                "usage": {**usage, "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}}}
    message = {"role": "assistant", "content": text}
    if tools:
        call = {"name": tools[0]["function"]["name"], "arguments": text}
        message = {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": call}]}
    return {"id": "x", "object": "chat.completion", "created": 1, "model": body["model"],
            "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if tools else "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


def claude_stream(reply):
    """The same Claude answer as server-sent events, for libraries that always stream."""
    block = reply["content"][0]
    delta = {"type": "text_delta", "text": block["text"]} if block["type"] == "text" else {
        "type": "input_json_delta", "partial_json": json.dumps(block["input"])}
    empty = {**block, "text": ""} if block["type"] == "text" else {**block, "input": {}}
    events = [{"type": "message_start", "message": {**reply, "content": [], "stop_reason": None}},
              {"type": "content_block_start", "index": 0, "content_block": empty},
              {"type": "content_block_delta", "index": 0, "delta": delta},
              {"type": "content_block_stop", "index": 0},
              {"type": "message_delta", "delta": {"stop_reason": reply["stop_reason"]}, "usage": {"output_tokens": 1}},
              {"type": "message_stop"}]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)


class Provider(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *args): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(body)
        reply = answer(self.path.split("?")[0], body)
        stream = self.path.endswith("/messages") and body.get("stream")
        data = (claude_stream(reply) if stream else json.dumps(reply)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream" if stream else "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def sent_schema(body):
    """Find the schema in a request. Returns (where it was, its strict flag, the schema)."""
    if tools := body.get("tools"):
        tool = tools[0]
        tool = tool["functionDeclarations"][0] if "functionDeclarations" in tool else tool.get("function", tool)
        for key in ("input_schema", "parameters", "parametersJsonSchema", "parameters_json_schema"):
            if key in tool:
                return "tool", tool.get("strict"), tool[key]
    if "schema" in (body.get("response_format") or {}):
        return "response_format", None, body["response_format"]["schema"]
    if fmt := (body.get("response_format") or {}).get("json_schema"):
        return "response_format", fmt.get("strict"), fmt["schema"]
    if fmt := (body.get("text") or {}).get("format"):
        return "text.format", fmt.get("strict"), fmt.get("schema")
    if fmt := (body.get("output_config") or {}).get("format") or body.get("output_format"):
        return "output_config.format", None, fmt.get("schema")
    config = body.get("generationConfig") or {}
    for key in ("responseSchema", "responseJsonSchema", "response_schema", "response_json_schema"):
        if key in config:
            return key, None, config[key]
    return "no schema in the request", None, None


# ---------- one function per library call: model class in, parsed result out ----------
GPT, CLAUDE, GEMINI = "gpt-5.2", "claude-opus-4-8", "gemini-3.5-flash"
ASK = [{"role": "user", "content": "hi"}]


def routes(url):
    def openai_client(cls="OpenAI"):
        import openai
        return getattr(openai, cls)(api_key="dummy", base_url=url + "/v1", max_retries=0)
    def claude_client(cls="Anthropic"):
        import anthropic
        return getattr(anthropic, cls)(api_key="dummy", base_url=url, max_retries=0)
    def gemini_client(vertex=False):
        from google import genai
        return genai.Client(api_key="dummy", vertexai=vertex, http_options={"base_url": url})

    def claude_parse(m):
        return claude_client().messages.parse(model=CLAUDE, max_tokens=99, messages=ASK, output_format=m).parsed_output
    def openai_chat(m):
        return openai_client().chat.completions.parse(model=GPT, messages=ASK, response_format=m).choices[0].message.parsed
    def openai_responses(m):
        return openai_client().responses.parse(model=GPT, input="hi", text_format=m).output_parsed
    def gemini(key, vertex=False):
        def run(m):
            schema = m if key == "response_schema" else m.model_json_schema()
            client = gemini_client(vertex)   # keep a reference, or the client closes itself
            return client.models.generate_content(
                model=GEMINI, contents="hi", config={"response_mime_type": "application/json", key: schema}).parsed
        return run
    def gemini_interactions(m):
        client = gemini_client()
        fmt = {"type": "text", "mime_type": "application/json", "schema": m.model_json_schema()}
        return client.interactions.create(model=GEMINI, input="hi", response_format=fmt).output_text
    def instructor_openai(mode):
        def run(m):
            import instructor
            client = instructor.from_openai(openai_client(), mode=instructor.Mode[mode])
            return client.chat.completions.create(model=GPT, messages=ASK, response_model=m)
        return run
    def instructor_claude(mode):
        def run(m):
            import instructor
            client = instructor.from_anthropic(claude_client(), mode=instructor.Mode[mode])
            return client.messages.create(model=CLAUDE, max_tokens=99, messages=ASK, response_model=m)
        return run
    def lc_openai(**kw):
        def run(m):
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(model=GPT, api_key="dummy", base_url=url + "/v1", max_retries=0)
            return llm.with_structured_output(m, **kw).invoke("hi")
        return run
    def lc_claude(**kw):
        def run(m):
            from langchain_anthropic import ChatAnthropic
            llm = ChatAnthropic(model=CLAUDE, api_key="dummy", base_url=url, max_retries=0)
            return llm.with_structured_output(m, **kw).invoke("hi")
        return run
    def lite(model, base):
        def run(m):
            import litellm
            litellm.suppress_debug_info = True
            r = litellm.completion(model=model, messages=ASK, response_format=m, api_key="dummy", api_base=base, num_retries=0)
            return r.choices[0].message.content
        return run
    def pai(vendor, native):
        def run(m):
            from pydantic_ai import Agent, NativeOutput
            if vendor == "openai":
                from pydantic_ai.models.openai import OpenAIChatModel
                from pydantic_ai.providers.openai import OpenAIProvider
                llm = OpenAIChatModel(GPT, provider=OpenAIProvider(openai_client=openai_client("AsyncOpenAI")))
            elif vendor == "anthropic":
                from pydantic_ai.models.anthropic import AnthropicModel
                from pydantic_ai.providers.anthropic import AnthropicProvider
                llm = AnthropicModel(CLAUDE, provider=AnthropicProvider(anthropic_client=claude_client("AsyncAnthropic")))
            else:
                from pydantic_ai.models.google import GoogleModel
                from pydantic_ai.providers.google import GoogleProvider
                llm = GoogleModel(GEMINI, provider=GoogleProvider(client=gemini_client()))
            return Agent(llm, output_type=NativeOutput(m) if native else m).run_sync("hi").output
        return run

    return {
        "anthropic messages.parse": claude_parse,
        "google-genai interactions.create": gemini_interactions,
        "google-genai response_schema": gemini("response_schema"),
        "google-genai response_schema, Vertex": gemini("response_schema", vertex=True),
        "google-genai response_json_schema": gemini("response_json_schema"),
        "instructor + anthropic TOOLS": instructor_claude("TOOLS"),
        "instructor + anthropic JSON_SCHEMA": instructor_claude("JSON_SCHEMA"),
        "instructor + openai TOOLS": instructor_openai("TOOLS"),
        "instructor + openai JSON_SCHEMA": instructor_openai("JSON_SCHEMA"),
        "langchain + anthropic default": lc_claude(),
        "langchain + anthropic json_schema": lc_claude(method="json_schema"),
        "langchain + openai default": lc_openai(),
        "langchain + openai function_calling": lc_openai(method="function_calling"),
        "litellm + anthropic": lite("anthropic/" + CLAUDE, url),
        "litellm + gemini": lite("gemini/" + GEMINI, url),
        "litellm + openai": lite("openai/" + GPT, url + "/v1"),
        "openai chat.completions.parse": openai_chat,
        "openai responses.parse": openai_responses,
        "pydantic-ai + anthropic default": pai("anthropic", False),
        "pydantic-ai + anthropic NativeOutput": pai("anthropic", True),
        "pydantic-ai + google default": pai("google", False),
        "pydantic-ai + google NativeOutput": pai("google", True),
        "pydantic-ai + openai default": pai("openai", False),
        "pydantic-ai + openai NativeOutput": pai("openai", True),
    }


# ---------- compare Pydantic's own schema with the one that was sent ----------
KEYWORDS = {"exclusiveMinimum": "gt", "minimum": "ge", "exclusiveMaximum": "lt", "maximum": "le",
            "multipleOf": "multiple_of", "pattern": "pattern", "minLength": "min_length", "maxLength": "max_length",
            "minItems": "min_length", "maxItems": "max_length", "uniqueItems": "unique", "minProperties": "min_length",
            "maxProperties": "max_length", "enum": "Literal", "const": "Literal", "format": "format"}
SPELLING = {k.lower(): k for k in KEYWORDS}
MAX_NODES = 20_000      # classes that use each other a lot expand into millions of paths


def same(value):
    """One spelling for equal values: 5, 5.0 and "5" match, and const "a" matches enum ["a"]."""
    if isinstance(value, list):
        return json.dumps(sorted(str(v) for v in value))
    try:
        return str(float(value))
    except (TypeError, ValueError):
        return str(value)


def limits(schema):
    """{"tags[]": {("minLength", "3.0"): 3}} plus {"tags[]": all description text there}."""
    found, texts, nodes = {}, {}, 0
    def walk(node, path, refs):
        nonlocal nodes
        if not isinstance(node, dict):
            return
        nodes += 1
        if nodes > MAX_NODES:
            raise SystemExit(f"stopped: this model expands to more than {MAX_NODES} nested fields. Check one of its smaller classes.")
        ref = node.get("$ref")
        if isinstance(ref, str) and ref not in refs:
            name = ref.rsplit("/", 1)[-1]
            walk((schema.get("$defs") or schema.get("definitions") or {}).get(name), path, refs | {ref})
        for key, value in node.items():
            keyword = SPELLING.get(key.replace("_", "").lower())
            if keyword == "const":
                keyword, value = "enum", [value]
            if keyword and value is not None:
                found.setdefault(path, {})[keyword, same(value)] = value
        texts[path] = texts.get(path, "") + str(node.get("description") or "") + "\n"
        for key in ("anyOf", "any_of", "oneOf", "allOf"):
            for branch in node.get(key) or []:
                walk(branch, path, refs)
        for name, child in (node.get("properties") or {}).items():
            walk(child, f"{path}.{name}".lstrip("."), refs)
        walk(node.get("items"), path + "[]", refs)
        walk(node.get("additionalProperties"), path + "{}", refs)
    walk(schema, "", frozenset())
    return found, texts


def in_text(value, text):
    if value is True:                    # uniqueItems has no number to look for
        return "unique" in text.lower()
    values = value if isinstance(value, list) else [value]
    return all(re.search(rf"(?<![\w.]){re.escape(str(v))}(?!\w)", text) for v in values)


def ask(run, model):
    """One call. Returns (where, strict, schema, error, result)."""
    SEEN.clear()
    error = result = None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            result = run(model)
        except ImportError as e:
            return "not installed", None, None, e, None
        except Exception as e:
            error = e
    return *(sent_schema(SEEN[0]) if SEEN else (None, None, None)), error, result


def compare(run, model, split=True):
    """Returns (where, strict, schema, [(path, keyword, value, status)], error)."""
    want, before = limits(model.model_json_schema())
    where, strict, schema, error, _ = ask(run, model)
    rows = []
    if where is None and split and len(model.model_fields) > 1:      # refused: find out which fields did it
        for name, info in model.model_fields.items():
            rows += compare(run, create_model(model.__name__, **{name: (info.annotation, info)}), split=False)[3]
        return where, strict, schema, rows, error
    have, after = limits(schema or {})
    named = {k for found in want.values() for k, _ in found if re.search(rf"\b({'const|enum|Literal' if k == 'enum' else k})\b", str(error))}
    for path, found in want.items():
        added = after.get(path, "").replace(before.get(path, "").strip() or "\0", "")
        for (keyword, key), value in found.items():
            if where is None:
                status = "rejected" if keyword in named else "blocked"
            elif (keyword, key) in have.get(path, {}):
                status = "sent"
            else:
                status = "moved" if in_text(value, added) else "dropped"
            rows.append((path, keyword, value, status))
    return where, strict, schema, rows, error


def label(path, keyword, value):
    return f"{path} {KEYWORDS[keyword]}={value}" if keyword != "enum" else f"{path} Literal{value}"


def never_in_schema(model):
    """Limits on top-level fields that Pydantic checks but leaves out of its own JSON schema."""
    found, _ = limits(model.model_json_schema())
    for name, info in model.model_fields.items():
        alias = info.validation_alias or name        # the schema uses the alias
        if not isinstance(alias, str):
            alias = next((a for a in getattr(alias, "choices", []) if isinstance(a, str)), name)
        shown = {KEYWORDS[k] for k, _ in found.get(alias, {})}
        for item in info.metadata:
            for arg in ("gt", "ge", "lt", "le", "multiple_of", "min_length", "max_length", "max_digits", "decimal_places"):
                if getattr(item, arg, None) is not None and arg not in shown:
                    yield f"{name} {arg}={getattr(item, arg)}"


def start():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}"


def load(spec):
    path, _, name = spec.rpartition(":")
    module_spec = importlib.util.spec_from_file_location("reader_models", path)
    module = importlib.util.module_from_spec(module_spec)
    sys.modules["reader_models"] = module
    module_spec.loader.exec_module(module)
    return getattr(module, name)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("model", nargs="?", help="file.py:ClassName")
    p.add_argument("--only", default="", help="only calls whose name contains this")
    p.add_argument("--schema", action="store_true", help="also print the schema that was sent")
    p.add_argument("--reply", help="JSON the fake model answers with; prints what each library does with it")
    args = p.parse_args()
    model = load(args.model) if args.model else Order
    REPLY.update(json.loads(args.reply) if args.reply else {})

    for text in never_in_schema(model):
        print(f"not in Pydantic's own JSON schema, so no library can send it: {text}")
    for name, run in routes(start()).items():
        if args.only not in name:
            continue
        if args.reply:
            where, _, _, error, result = ask(run, model)
            got = f"{type(error).__name__}" if error else f"returned {type(result).__name__}: {str(result)[:60]}"
            print(f"{name:40} {len(SEEN)} request(s), {got}")
            continue
        where, strict, schema, rows, error = compare(run, model)
        if where == "not installed":
            print(f"\n{name}: skipped, {error}")
            continue
        print(f"\n{name}  [{where or 'nothing sent, ' + type(error).__name__}{'' if strict is None else f', strict={strict}'}]")
        for status in ("sent", "moved", "dropped", "rejected", "blocked"):
            if these := [label(*row[:3]) for row in rows if row[3] == status]:
                word = "sent alone" if where is None and status == "sent" else status
                print(f"  {word:11}{', '.join(these)}")
        if where is None:
            short = re.sub(r"\[type=.*?\]|For further information visit \S+", "", str(error))
            print("  error      " + " ".join(short.split())[:140])
        if args.schema and schema:
            print(json.dumps(schema, indent=2))

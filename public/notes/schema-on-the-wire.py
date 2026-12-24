"""Print the JSON schema your LLM library really sends for a Pydantic model.

  python schema-on-the-wire.py                      # built-in example model
  python schema-on-the-wire.py mymodels.py:Ticket   # your own model
  python schema-on-the-wire.py mymodels.py:Ticket --full
  python schema-on-the-wire.py --only openai        # routes whose name contains "openai"

Starts a fake provider on 127.0.0.1, gives every library a dummy key and that
address, and prints what arrives. No key, no real API, and any connection to
another address is blocked. Libraries that aren't installed are skipped.
It shows the request. It can't show what a real model would answer.
"""
import argparse, importlib.util, json, os, socket, sys, threading, warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

from pydantic import BaseModel, Field

os.environ.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false", PYDANTIC_AI_NO_BANNER="1")
warnings.filterwarnings("ignore", category=DeprecationWarning)

def local_only(real):
    def guarded(sock, address):
        if sock.family != socket.AF_UNIX and address[0] not in ("127.0.0.1", "::1"):
            raise OSError(f"blocked: {address}")
        return real(sock, address)
    return guarded
socket.socket.connect = local_only(socket.socket.connect)
socket.socket.connect_ex = local_only(socket.socket.connect_ex)

SEEN = []          # every request body that arrived
REPLY = {}         # what the fake model "answers"


class Example(BaseModel):
    scores: dict[str, int]
    rating: int = Field(ge=1, le=5)
    code: str = Field(min_length=3, max_length=8)
    tags: list[str] = Field(min_length=2, max_length=4)
    priority: str = "normal"
    note: Optional[str] = None


class Provider(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *args): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(body)
        reply, kind = answer(self.path, body), "application/json"
        out = json.dumps(reply).encode()
        if body.get("stream"):           # pydantic-ai streams from Anthropic
            out, kind = claude_stream(reply), "text/event-stream"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)


def answer(path, body):
    text, tools = json.dumps(REPLY), body.get("tools")
    if "generateContent" in path:
        part = {"text": text}
        if tools:
            part = {"functionCall": {"name": tools[0]["functionDeclarations"][0]["name"], "args": REPLY}}
        return {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2}}
    if path.endswith("/messages"):
        block = {"type": "text", "text": text}
        if tools:
            block = {"type": "tool_use", "id": "toolu_1", "name": tools[0]["name"], "input": REPLY}
        return {"id": "msg_1", "type": "message", "role": "assistant", "model": body["model"], "content": [block],
                "stop_reason": "tool_use" if tools else "end_turn", "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1}}
    if path.endswith("/responses"):
        item = {"type": "message", "id": "m1", "role": "assistant", "status": "completed",
                "content": [{"type": "output_text", "text": text, "annotations": []}]}
        if tools:
            item = {"type": "function_call", "id": "f1", "call_id": "c1", "name": tools[0]["name"],
                    "arguments": text, "status": "completed"}
        return {"id": "r1", "object": "response", "created_at": 1, "model": body["model"], "status": "completed",
                "output": [item], "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
                "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2,
                          "input_tokens_details": {"cached_tokens": 0},
                          "output_tokens_details": {"reasoning_tokens": 0}}}
    message = {"role": "assistant", "content": text}
    if tools:
        message = {"role": "assistant", "content": None, "tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": tools[0]["function"]["name"], "arguments": text}}]}
    return {"id": "x", "object": "chat.completion", "created": 1, "model": body["model"],
            "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if tools else "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


def claude_stream(reply):
    block = reply["content"][0]
    if block["type"] == "text":
        start, delta = {"type": "text", "text": ""}, {"type": "text_delta", "text": block["text"]}
    else:
        start, delta = {**block, "input": {}}, {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
    events = [
        {"type": "message_start", "message": {**reply, "content": [], "stop_reason": None}},
        {"type": "content_block_start", "index": 0, "content_block": start},
        {"type": "content_block_delta", "index": 0, "delta": delta},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": reply["stop_reason"], "stop_sequence": None},
         "usage": {"output_tokens": 1}},
        {"type": "message_stop"}]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


def sent_schema(body):
    """Find the schema in a request body. Returns (where, strict flag, schema)."""
    if tools := body.get("tools"):
        tool = tools[0]
        if "functionDeclarations" in tool:
            tool = tool["functionDeclarations"][0]
            key = "parameters_json_schema" if "parameters_json_schema" in tool else "parameters"
            return "tools." + key, None, tool.get(key)
        tool = tool.get("function", tool)
        key = "input_schema" if "input_schema" in tool else "parameters"
        return "tools." + key, tool.get("strict"), tool.get(key)
    if fmt := (body.get("response_format") or {}).get("json_schema"):
        return "response_format", fmt.get("strict"), fmt["schema"]
    if fmt := (body.get("text") or {}).get("format"):
        return "text.format", fmt.get("strict"), fmt.get("schema")
    if fmt := (body.get("output_config") or {}).get("format"):
        return "output_config.format", None, fmt.get("schema")
    config = body.get("generationConfig") or {}
    for key in ("responseSchema", "responseJsonSchema"):
        if key in config:
            return key, None, config[key]
    return "no schema field", None, None


GPT, CLAUDE, GEMINI = "gpt-5.2", "claude-opus-4-8", "gemini-3.5-flash"
ASK = [{"role": "user", "content": "hi"}]


def routes(url):
    """name -> function(model class) that makes one request and returns the parsed result."""
    def openai_client():
        import openai
        return openai.OpenAI(api_key="dummy", base_url=url + "/v1", max_retries=0)
    def claude_client():
        import anthropic
        return anthropic.Anthropic(api_key="dummy", base_url=url, max_retries=0)
    def gemini_client(vertex=False):
        from google import genai
        return genai.Client(api_key="dummy", vertexai=vertex, http_options={"base_url": url})

    def openai_chat(m):
        r = openai_client().chat.completions.parse(model=GPT, messages=ASK, response_format=m)
        return r.choices[0].message.parsed
    def openai_responses(m):
        return openai_client().responses.parse(model=GPT, input="hi", text_format=m).output_parsed
    def claude_parse(m):
        return claude_client().messages.parse(model=CLAUDE, max_tokens=99, messages=ASK, output_format=m).parsed_output
    def gemini(vertex, key):
        def run(m):
            schema = m if key == "response_schema" else m.model_json_schema()
            client = gemini_client(vertex)
            r = client.models.generate_content(
                model=GEMINI, contents="hi", config={"response_mime_type": "application/json", key: schema})
            return m.model_validate_json(r.text)
        return run

    def instructor_openai(mode):
        def run(m):
            import instructor
            c = instructor.from_openai(openai_client(), mode=instructor.Mode[mode])
            return c.chat.completions.create(model=GPT, messages=ASK, response_model=m, max_retries=0)
        return run
    def instructor_claude(mode):
        def run(m):
            import instructor
            c = instructor.from_anthropic(claude_client(), mode=instructor.Mode[mode])
            return c.messages.create(model=CLAUDE, max_tokens=99, messages=ASK, response_model=m, max_retries=0)
        return run
    def instructor_gemini(mode):
        def run(m):
            import instructor
            c = instructor.from_genai(gemini_client(), mode=instructor.Mode[mode])
            return c.chat.completions.create(model=GEMINI, messages=ASK, response_model=m, max_retries=0)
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

    def pai(vendor, native):
        def run(m):
            from pydantic_ai import Agent, NativeOutput
            if vendor == "openai":
                from openai import AsyncOpenAI
                from pydantic_ai.models.openai import OpenAIChatModel
                from pydantic_ai.providers.openai import OpenAIProvider
                llm = OpenAIChatModel(GPT, provider=OpenAIProvider(
                    openai_client=AsyncOpenAI(api_key="dummy", base_url=url + "/v1", max_retries=0)))
            elif vendor == "anthropic":
                from anthropic import AsyncAnthropic
                from pydantic_ai.models.anthropic import AnthropicModel
                from pydantic_ai.providers.anthropic import AnthropicProvider
                llm = AnthropicModel(CLAUDE, provider=AnthropicProvider(
                    anthropic_client=AsyncAnthropic(api_key="dummy", base_url=url, max_retries=0)))
            else:
                from pydantic_ai.models.google import GoogleModel
                from pydantic_ai.providers.google import GoogleProvider
                llm = GoogleModel(GEMINI, provider=GoogleProvider(client=gemini_client()))
            return Agent(llm, output_type=NativeOutput(m) if native else m, retries=0).run_sync("hi").output
        return run

    return {
        "anthropic messages.parse": claude_parse,
        "google-genai response_schema": gemini(False, "response_schema"),
        "google-genai response_schema, Vertex": gemini(True, "response_schema"),
        "google-genai response_json_schema": gemini(False, "response_json_schema"),
        "instructor anthropic TOOLS": instructor_claude("TOOLS"),
        "instructor anthropic JSON_SCHEMA": instructor_claude("JSON_SCHEMA"),
        "instructor genai TOOLS": instructor_gemini("TOOLS"),
        "instructor genai JSON": instructor_gemini("JSON"),
        "instructor openai TOOLS": instructor_openai("TOOLS"),
        "instructor openai TOOLS_STRICT": instructor_openai("TOOLS_STRICT"),
        "instructor openai JSON_SCHEMA": instructor_openai("JSON_SCHEMA"),
        "langchain anthropic default": lc_claude(),
        "langchain anthropic json_schema": lc_claude(method="json_schema"),
        "langchain openai default": lc_openai(),
        "langchain openai function_calling": lc_openai(method="function_calling"),
        "openai chat.completions.parse": openai_chat,
        "openai responses.parse": openai_responses,
        "pydantic-ai anthropic default": pai("anthropic", False),
        "pydantic-ai anthropic NativeOutput": pai("anthropic", True),
        "pydantic-ai google default": pai("google", False),
        "pydantic-ai google NativeOutput": pai("google", True),
        "pydantic-ai openai default": pai("openai", False),
        "pydantic-ai openai NativeOutput": pai("openai", True),
    }


def capture(run, model):
    """One request. Returns (where, strict, schema, warnings, error, parsed)."""
    SEEN.clear()
    error = parsed = None
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            parsed = run(model)
        except ImportError as e:
            return None, None, None, [], f"not installed ({e.name})", None
        except Exception as e:
            error = f"{type(e).__name__}: {e}".split("\n")[0]
    notes = [str(w.message) for w in caught if not issubclass(w.category, (DeprecationWarning, ResourceWarning))]
    if SEEN:
        return *sent_schema(SEEN[0]), notes, error, parsed
    return None, None, None, notes, error, parsed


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
    p.add_argument("--only", default="")
    p.add_argument("--full", action="store_true", help="print the whole schema, not one line per field")
    args = p.parse_args()
    model = load(args.model) if args.model else Example

    for name, run in routes(start()).items():
        if args.only not in name:
            continue
        where, strict, schema, notes, error, _ = capture(run, model)
        print(f"\n## {name}")
        if schema is None:
            print("   ", "nothing sent:" if where is None else where, error or "")
            continue
        print(f"    sent in {where}" + ("" if strict is None else f", strict={strict}"))
        if args.full or not schema.get("properties"):
            print(json.dumps(schema, indent=2))
        else:
            for field, value in schema["properties"].items():
                print(f"    {field}: {json.dumps(value)}")
            print(f"    required: {json.dumps(schema.get('required'))}")
        for note in notes:
            print("    warning:", note[:160])

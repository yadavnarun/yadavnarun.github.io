#!/usr/bin/env python3
"""Do your installed OpenAI, Anthropic and LiteLLM packages warn or lose data when you dump a reply?

    python sdk_response_dump_check.py

Starts a fake provider on 127.0.0.1, sends made-up replies through the real SDKs, dumps the
response objects and looks for the part that is at risk. SDKs that aren't installed are skipped.
Connections to any other address are blocked, and the block is tested before anything runs.
No key needed, no real API call.
"""
import http.server
import json
import os
import socket
import sys
import threading
import warnings
from importlib.metadata import version
from typing import List, Union

os.environ.update(LITELLM_LOCAL_MODEL_COST_MAP="True", OPENAI_API_KEY="x", ANTHROPIC_API_KEY="x")
real_connect, real_lookup = socket.socket.connect, socket.getaddrinfo

def connect(self, address):
    if self.family in (socket.AF_INET, socket.AF_INET6) and address[0] != "127.0.0.1":
        raise OSError(f"blocked {address[0]}")
    return real_connect(self, address)

def lookup(host, *args, **kw):
    if host not in ("127.0.0.1", b"127.0.0.1"):
        raise OSError(f"blocked {host}")
    return real_lookup(host, *args, **kw)

socket.socket.connect = socket.socket.connect_ex = connect
socket.getaddrinfo = lookup

def outside_is_blocked():
    for attempt in (lambda: socket.create_connection(("example.com", 443), 3),
                    lambda: socket.socket().connect(("1.1.1.1", 443)),
                    lambda: socket.socket().connect_ex(("1.1.1.1", 443))):
        try:
            attempt()
            return False
        except OSError as error:
            if "blocked" not in str(error):
                return False
    return True

if not outside_is_blocked():
    sys.exit("The network block doesn't work here, so I stop before any SDK runs.")

from pydantic import BaseModel, create_model

K = "KEEPME"
reply = {}

class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body, kind = reply["body"], "application/json"
        if isinstance(body, list):
            body, kind = "".join(f"data: {json.dumps(x)}\n\n" for x in body) + "data: [DONE]\n\n", "text/event-stream"
        else:
            body = json.dumps(body)
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body.encode())))
        self.end_headers()
        self.wfile.write(body.encode())

class Answer(BaseModel):
    answer: str

class MyOwn(BaseModel):
    text: str = K

def show(name, obj, kept=lambda d: K in str(d)):
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        out = obj.model_dump()
        out2 = json.loads(obj.model_dump_json())
    texts = [str(w.message) for w in seen if "Pydantic serializer" in str(w.message)]
    result = "kept" if kept(out) and kept(out2) else "LOST"
    print(f"{name:<52} {'yes' if texts else 'no':<6} {result}")
    if "--text" in sys.argv and texts:
        print("    " + texts[0].replace("\n", "\n    "))

ASK = [{"role": "user", "content": "q"}]

def chat(message, **top):
    choice = {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", **message}}
    usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
    return {"id": "c", "object": "chat.completion", "created": 1, "model": "m", "choices": [choice], "usage": usage, **top}

def openai_cases(base):
    import openai
    client = openai.OpenAI(base_url=base + "/v1", max_retries=0)

    def ask(body):
        reply["body"] = body
        return client.chat.completions.create(model="m", messages=ASK)

    show("openai chat, normal", ask(chat({"content": K})))
    show("openai chat, content is a list", ask(chat({"content": [{"type": "text", "text": K}]})))
    show("openai chat, usage number sent as a string", ask(chat({"content": "x"}, usage={"prompt_tokens": K})))
    call = {"id": "t", "type": "function", "function": {"name": "f", "arguments": {"a": K}}}
    show("openai chat, tool arguments as an object", ask(chat({"content": None, "tool_calls": [call]})))
    show("openai chat, unknown tool type", ask(chat({"content": None, "tool_calls": [{"id": "t", "type": "new", "x": K}]})))
    show("openai chat, unknown extra field", ask(chat({"content": "x", "reasoning_content": K})))
    reply["body"] = chat({"content": json.dumps({"answer": K})})
    show("openai chat.completions.parse, parsed answer", client.chat.completions.parse(model="m", messages=ASK, response_format=Answer),
         lambda d: d["choices"][0]["message"].get("parsed") == {"answer": K})

    def response(*output):
        return {"id": "r", "object": "response", "created_at": 1, "model": "m", "status": "completed", "output": list(output),
                "parallel_tool_calls": True, "tool_choice": "auto", "tools": []}

    text = {"type": "output_text", "annotations": []}
    message = {"id": "m", "type": "message", "role": "assistant", "status": "completed"}
    reply["body"] = response({**message, "content": [{**text, "text": K}]})
    show("openai responses, normal", client.responses.create(model="m", input="q"))
    reply["body"] = response({"type": "brand_new", "id": "x", "data": K})
    show("openai responses, unknown output item", client.responses.create(model="m", input="q"))
    reply["body"] = response({**message, "content": [{**text, "text": json.dumps({"answer": K})}]})
    show("openai responses.parse, parsed answer", client.responses.parse(model="m", input="q", text_format=Answer),
         lambda d: d["output"][0]["content"][0].get("parsed") == {"answer": K})

def anthropic_cases(base):
    import anthropic
    client = anthropic.Anthropic(base_url=base, max_retries=0)

    def message(*content):
        reply["body"] = {"id": "a", "type": "message", "role": "assistant", "model": "m", "content": list(content),
                         "stop_reason": "end_turn", "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
        return dict(model="m", max_tokens=9, messages=ASK)

    show("anthropic messages, normal", client.messages.create(**message({"type": "text", "text": K})))
    show("anthropic messages, unknown content block", client.messages.create(**message({"type": "brand_new", "data": K})))
    ask = message({"type": "text", "text": json.dumps({"answer": K})})
    parsed = client.messages.parse(**ask, output_format=Answer)
    assert parsed.parsed_output == Answer(answer=K)
    show("anthropic messages.parse, parsed answer", parsed, lambda d: "parsed_output" in str(d))
    show("anthropic messages.parse, raw JSON text", parsed)

def litellm_cases(base):
    import litellm
    from litellm.types.utils import Choices, Delta, Message, ModelResponseStream, StreamingChoices
    litellm.suppress_debug_info = True

    def ask(body, **kw):
        reply["body"] = body
        return litellm.completion(model="openai/m", api_base=base + "/v1", api_key="x", messages=ASK, num_retries=0, **kw)

    show("litellm completion, normal", ask(chat({"content": K})))
    call = {"id": "t", "type": "function", "function": {"name": "f", "arguments": json.dumps({"a": K})}}
    show("litellm completion, tool call", ask(chat({"content": None, "tool_calls": [call]})))
    piece = {"id": "c", "object": "chat.completion.chunk", "created": 1, "model": "m"}
    chunks = [{**piece, "choices": [{"index": 0, "delta": {"role": "assistant", "content": K}, "finish_reason": None}]},
              {**piece, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}]
    show("litellm stream, first chunk", next(iter(ask(chunks, stream=True))))
    show("litellm script from issue 17631", ModelResponseStream(choices=[StreamingChoices(
        delta=Delta(content="x"), finish_reason="stop", provider_specific_fields={"message": Message(content=K)})]))
    old = create_model("OldResponse", choices=(List[Union[Choices, StreamingChoices]], ...))
    show("litellm Choices in the old union annotation", old.model_construct(choices=ask(chat({"content": K})).choices))
    changed = ask(chat({"content": "x"}))
    changed.choices[0].message = MyOwn()
    show("litellm reply, message replaced by my own model", changed)

if __name__ == "__main__":
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    print(f"pydantic {version('pydantic')}, outside traffic blocked\n\n{'case':<52} {'warns':<6} data")
    for name, cases in (("openai", openai_cases), ("anthropic", anthropic_cases), ("litellm", litellm_cases)):
        try:
            print(f"-- {name} {version(name)}")
        except Exception:
            print(f"-- {name} not installed, skipped")
            continue
        cases(base)
    server.shutdown()

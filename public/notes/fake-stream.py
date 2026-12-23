"""Does your LLM client still see tool calls after a failover?

A tiny local server plays the provider and always answers "one sentence plus one
tool call". The same request goes through LiteLLM twice: once with a model name
LiteLLM knows, once with a made-up deployment name. Nothing leaves your machine.

    uv run --python 3.13 --with litellm==1.80.0 fake-stream.py

From https://narun.in/notes/llm-failover-lost-tool-calls (MIT licence)
"""
import json
import os
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"  # don't fetch the price list
import litellm  # noqa: E402

litellm.suppress_debug_info = True
WORDS = "Sure, let me look that order up for you right now.".split(" ")
PACE = 0.05  # seconds between words, like a real model


def items():
    text = {"type": "output_text", "text": " ".join(WORDS), "annotations": []}
    return [
        {"type": "message", "id": "msg_1", "role": "assistant", "status": "completed", "content": [text]},
        {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "get_order",
         "arguments": '{"order_id": "A-1042"}', "status": "completed"},
    ]


def response(model, output, status="completed"):
    return {"id": "resp_1", "object": "response", "created_at": 1, "status": status, "model": model,
            "output": output, "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
            "temperature": 1.0, "top_p": 1.0, "error": None, "incomplete_details": None,
            "instructions": None, "metadata": {},
            "usage": {"input_tokens": 9, "output_tokens": 20, "total_tokens": 29,
                      "input_tokens_details": {"cached_tokens": 0},
                      "output_tokens_details": {"reasoning_tokens": 0}}}


class Provider(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Provider.seen.append(bool(body.get("stream")))
        self.send_response(200)
        if not body.get("stream"):  # the client asked for one big answer
            time.sleep(PACE * len(WORDS))
            data = json.dumps(response(body["model"], items())).encode()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            return self.wfile.write(data)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        n = 0

        def send(kind, **fields):
            nonlocal n
            event = {"type": kind, "sequence_number": n, **fields}
            self.wfile.write(f"event: {kind}\ndata: {json.dumps(event)}\n\n".encode())
            self.wfile.flush()
            n += 1

        message, call = items()
        send("response.created", response=response(body["model"], [], "in_progress"))
        send("response.output_item.added", output_index=0, item={**message, "content": []})
        for word in WORDS:
            time.sleep(PACE)
            send("response.output_text.delta", output_index=0, content_index=0, item_id="msg_1", delta=word + " ")
        send("response.output_item.done", output_index=0, item=message)
        send("response.output_item.added", output_index=1, item={**call, "arguments": ""})
        send("response.function_call_arguments.done", output_index=1, item_id="fc_1", arguments=call["arguments"])
        send("response.output_item.done", output_index=1, item=call)
        send("response.completed", response=response(body["model"], [message, call]))


def run(model, url):
    """A plain agent loop: speak text as it arrives, collect tools from finished items."""
    start, first, text, tools, kinds = time.perf_counter(), None, "", [], Counter()
    tool = {"type": "function", "name": "get_order", "parameters": {
        "type": "object", "properties": {"order_id": {"type": "string"}}}}
    for event in litellm.responses(model=f"openai/{model}", input="Where is my order?", tools=[tool],
                                   stream=True, api_base=url, api_key="not-a-real-key"):
        kind = getattr(event.type, "value", event.type)
        kinds[kind] += 1
        if kind == "response.output_text.delta":
            first = first or time.perf_counter() - start
            text += event.delta
        if kind == "response.output_item.done":
            item = event.item if isinstance(event.item, dict) else event.item.model_dump()
            if item["type"] == "function_call":
                tools.append(item["name"])
    print(f"\n{model}")
    print(f"  provider was asked to stream : {Provider.seen[-1]}")
    print(f"  first text after             : {first * 1000:.0f} ms" if first else "  first text after             : never")
    print(f"  text                         : {text.strip()}")
    print(f"  tool calls the agent saw     : {tools or 'NONE'}")
    print(f"  events                       : {dict(kinds)}")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/v1"
    run("gpt-4.1", url)
    run("gpt-4.1-backup-eu", url)
    litellm.register_model({"openai/gpt-4.1-backup-eu": {**litellm.model_cost["gpt-4.1"]}})
    print("\n--- after register_model() ---")
    run("gpt-4.1-backup-eu", url)
    server.shutdown()

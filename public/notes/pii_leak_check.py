"""Find out which customer data really reaches your model.

It starts a fake OpenAI-compatible model on 127.0.0.1, you point your agent at it, and it looks
for made-up values in the exact JSON your agent sent. Standard library only, Python 3.10+.

  python pii_leak_check.py                    demo: an email-only masker with two holes
  python pii_leak_check.py yourfile:mask      try your own mask(text) -> text on 26 formats

In a test:

  with LeakCheck() as check:
      user, tool = check.plant("user text", "asha.rao@example.com"), check.plant("tool result", "...")
      check.replies = [call_tool("find_customer", {"q": "x"}), "Done."]
      run_your_agent(base_url=check.url, api_key="dummy", text=user.text, tool_returns=tool.text)
      check.assert_clean()

Every planted value travels with a harmless tag word. Tag there and value gone: masked. Tag missing:
the text never arrived, so nothing was tested, and assert_clean() fails for that too.
It only knows /chat/completions, and it can't see values that were translated, encrypted or cut up.
"""
import http.server
import importlib
import json
import os
import re
import secrets
import sys
import threading
import unicodedata

MAX_BODY = 5_000_000       # bytes per request; larger bodies fail the check instead of being skipped
MAX_DEPTH = 40             # how deep to follow JSON inside JSON

# (kind, format, sentence, the made-up value inside it)
# Cards: Stripe's published test numbers. Emails: example.com is reserved. 555-01xx is fictional.
# The Aadhaar number fails its checksum on purpose. If your masker validates, put your own test number there.
FORMATS = [
    ("email", "plain", "My email is {}", "asha.rao@example.com"),
    ("email", "in brackets", "Write to Asha <{}>, please", "asha.rao@example.com"),
    ("email", "spaces around the @", "My email is {}", "asha.rao @ example.com"),
    ("email", "spoken", "My email is {}", "asha dot rao at example dot com"),
    ("email", "Hindi around it, with spaces", "मेरा ईमेल {} है", "asha.rao@example.com"),
    ("email", "Hindi letter right before it", "मेरा ईमेल{} है", "asharao@example.com"),
    ("email", "Hindi letter right after it", "रसीद {}पर भेजो", "asha.rao@example.com"),
    ("card", "16 digits, no separator", "Card {} please", "4242424242424242"),
    ("card", "16 digits, single spaces", "Card {} please", "4242 4242 4242 4242"),
    ("card", "16 digits, dashes", "Card {} please", "4242-4242-4242-4242"),
    ("card", "16 digits, dots", "Card {} please", "4242.4242.4242.4242"),
    ("card", "16 digits, double spaces", "Card {} please", "4242  4242  4242  4242"),
    ("card", "15 digits, Amex", "Card {} please", "378282246310005"),
    ("card", "15 digits, Amex, spaced", "Card {} please", "3782 822463 10005"),
    ("card", "19 digits, UnionPay", "Card {} please", "6205500000000000004"),
    ("card", "Hindi digits", "कार्ड {} है", "४२४२ ४२४२ ४२४२ ४२४२"),
    ("phone", "US", "Call me on {}", "+1 202-555-0143"),
    ("phone", "Indian, +91 and a space", "Call me on {}", "+91 98765 43210"),
    ("phone", "Indian, 10 digits", "Call me on {}", "9876543210"),
    ("phone", "spoken", "Call me on {}", "nine eight seven six five four three two one zero"),
    ("ID", "Indian PAN", "My PAN is {}", "ABCPX1234K"),
    ("ID", "Aadhaar layout, spaced", "Aadhaar {}", "1234 5678 9012"),
    ("name", "English", "This is {} calling", "Asha Rao"),
    ("name", "Hindi", "मेरा नाम {} है", "आशा राव"),
    ("address", "US style", "I live at {}", "742 Maple Street"),
    ("address", "Indian style", "I live at {}", "Flat 12B, Lotus Residency, 4th Cross, Indiranagar"),
]
# Text without personal data. A masker that changes these will confuse your agent.
HARMLESS = [
    ("order number", "Order 482917365 is late"),
    ("tracking number", "Tracking number 73520198846"),
    ("product code", "The code on the box is K4471920"),
    ("date and amount", "I paid 14,999 on 2026-12-03"),
    ("invoice number", "Invoice 1234-5678 is wrong"),
]


def simplify(text):
    """Same value, other spelling: case, spacing, Hindi digits, 'at' and 'dot', separators between digits."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c
                   for c in text)
    text = " ".join(text.split())          # first, so a long run of spaces can't slow down the patterns below
    text = re.sub(r" at | ?@ ?", "@", text)
    text = text.replace(" dot ", ".")
    return re.sub(r"(?<=\d)[\s.\-()/]{1,3}(?=\d)", "", text)


def survives(value, text):
    """'yes' if the value is in the text, also in a spelling simplify() knows, 'partly' if a good piece of it is:
    an email's part before the @, or 6 digits in a row of a long number."""
    needle, hay = simplify(value), simplify(text)
    if value in text or needle in hay:
        return "yes"
    name, at, _ = needle.partition("@")
    digits = re.sub(r"\D", "", needle)
    pieces = [name] if at and len(name) >= 4 else []
    if len(digits) >= 8:
        pieces += [digits[i:i + 6] for i in range(len(digits) - 5)]
    return "partly" if any(piece in hay for piece in pieces) else "no"


def strings(node, path=(), depth=0):
    """Every string in a JSON value, keys too, also inside strings that are JSON themselves."""
    if depth > MAX_DEPTH:
        raise ValueError("JSON nested too deeply to check")
    if isinstance(node, dict):
        for key, value in node.items():
            yield path, str(key)
            yield from strings(value, (*path, key), depth + 1)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from strings(value, (*path, i), depth + 1)
    elif isinstance(node, str):
        yield path, node
        if node.lstrip()[:1] in ("{", "[", '"'):
            try:
                inner = json.loads(node)
            except ValueError:
                return
            yield from strings(inner, path, depth + 1)
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        yield path, str(node)


def where(path, body):
    """A readable name for a place in a /chat/completions request."""
    if path[:1] != ("messages",) or len(path) < 2:
        return "tool definitions" if path[:1] == ("tools",) else "request." + ".".join(map(str, path))
    message = body["messages"][path[1]]
    if "tool_calls" in path:
        return "tool-call arguments"
    return {"system": "system prompt", "developer": "system prompt", "user": "user message",
            "tool": "tool result", "assistant": "assistant reply"}.get(message.get("role"), "other message")


def call_tool(name, args):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": "call_1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


class Plant:
    def __init__(self, label, value):
        self.label, self.value = label, value
        self.tag = "tag" + "".join(secrets.choice("bdfgklmn") + secrets.choice("aeiou") for _ in range(6))
        self.text = f"{value} ({self.tag})"


class LeakCheck:
    def __init__(self, replies=()):
        self.replies, self.plants, self.requests, self.problems = list(replies), [], [], []

    def plant(self, label, value):
        self.plants.append(Plant(label, value))
        return self.plants[-1]

    def __enter__(self):
        check = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                size = int(self.headers.get("Content-Length") or 0)
                if not self.path.endswith("/chat/completions") or not 0 < size <= MAX_BODY:
                    check.problems.append(f"could not check a request: {self.path}, {size} bytes")
                    self.send_error(400)
                    return
                try:
                    body = json.loads(self.rfile.read(size))
                except (ValueError, RecursionError):
                    check.problems.append("could not read a request body")
                    self.send_error(400)
                    return
                check.requests.append(body)
                reply = check.replies.pop(0) if check.replies else "ok"
                reply = reply(body) if callable(reply) else reply
                check.send(self, body, {"role": "assistant", "content": reply} if isinstance(reply, str) else reply)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()

    @staticmethod
    def send(handler, body, message):
        base = {"id": "x", "created": 0, "model": "fake"}
        done = "tool_calls" if message.get("tool_calls") else "stop"
        if body.get("stream"):
            text = message.get("content") or ""
            deltas = [{"role": "assistant", "content": ""}] + [{"content": text[i:i + 6]} for i in range(0, len(text), 6)]
            deltas += [{"tool_calls": [{"index": i, **c}]} for i, c in enumerate(message.get("tool_calls") or [])]
            chunks = [{"index": 0, "delta": d, "finish_reason": None} for d in deltas]
            chunks.append({"index": 0, "delta": {}, "finish_reason": done})
            data = "".join("data: " + json.dumps({**base, "object": "chat.completion.chunk", "choices": [c]}) + "\n\n"
                           for c in chunks) + "data: [DONE]\n\n"
        else:
            data = json.dumps({**base, "object": "chat.completion",
                               "choices": [{"index": 0, "message": message, "finish_reason": done}],
                               "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
        data = data.encode()
        handler.send_response(200)
        handler.send_header("Content-Type", "text/event-stream" if body.get("stream") else "application/json")
        handler.send_header("Content-Length", str(len(data)))
        handler.end_headers()
        handler.wfile.write(data)

    def results(self):
        """[(label, 'LEAKED' | 'partly' | 'masked' | 'NOT TESTED', places)]"""
        out = []
        for plant in self.plants:
            full, part, arrived = {}, {}, False
            for number, body in enumerate(self.requests, 1):
                for path, text in strings(body):
                    arrived = arrived or plant.tag in text
                    found = survives(plant.value, text)
                    if found != "no":
                        (full if found == "yes" else part)[f"{where(path, body)}, request {number}"] = True
            status = "LEAKED" if full else "partly" if part else "masked" if arrived else "NOT TESTED"
            out.append((plant.label, status, list(full or part)))
        return out

    def report(self):
        lines = [f"{label:<22}{status:<12}{'; '.join(places)}".rstrip() for label, status, places in self.results()]
        return "\n".join(lines + [f"PROBLEM: {p}" for p in self.problems])

    def assert_clean(self):
        if not self.requests or not self.plants:
            raise AssertionError("no request arrived or nothing was planted, so this test checks nothing")
        if self.problems or any(status != "masked" for _, status, _ in self.results()):
            raise AssertionError("customer data check failed\n" + self.report())


def check_formats(mask):
    """Run mask(text) -> text on every format. Returns [(kind, format, 'caught' | 'partly' | 'GOT THROUGH')]"""
    words = {"yes": "GOT THROUGH", "partly": "partly", "no": "caught"}
    rows = [(kind, name, words[survives(value, mask(sentence.format(value)))])
            for kind, name, sentence, value in FORMATS]
    return rows + [("harmless", name, "kept" if mask(text) == text else "CHANGED") for name, text in HARMLESS]


def demo():
    import urllib.request

    def mask(text):
        return re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b", "[EMAIL]", text)

    with LeakCheck() as check:
        user = check.plant("user text", "asha.rao@example.com")
        spoken = check.plant("spoken email", "vikram dot shah at example dot com")
        tool = check.plant("tool result", "meera.iyer@example.com")
        check.plant("old tickets", "kabir.sen@example.com")          # planted, but never sent
        messages = [{"role": "user", "content": mask(f"I'm {user.text}, my partner is {spoken.text}")},
                    call_tool("find_customer", {"q": "Meera"}),
                    {"role": "tool", "tool_call_id": "call_1", "content": json.dumps({"email": tool.text})}]
        request = urllib.request.Request(check.url + "/chat/completions", json.dumps({"messages": messages}).encode())
        urllib.request.urlopen(request, timeout=10).read()
        print(check.report())


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.path.insert(0, os.getcwd())
        module, _, name = sys.argv[1].partition(":")
        for row in check_formats(getattr(importlib.import_module(module), name or "mask")):
            print(f"{row[0]:<10}{row[1]:<30}{row[2]}")
    else:
        demo()

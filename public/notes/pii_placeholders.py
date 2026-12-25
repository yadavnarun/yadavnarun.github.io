"""LangChain middleware: the model sees <EMAIL_kfbacpdlmoae>, your tool gets the real address.

Masks the messages right before they are sent, so system prompt, old messages, tool results and
tool-call arguments all pass through it. Tools you name get the real values back.
Tested with langchain 1.7.1. Put it LAST in the middleware list, so nothing adds text after it.

  masker = Placeholders(PATTERNS, restore_for={"send_receipt"})
  agent = create_agent(model, tools, middleware=[masker])
  result = agent.invoke({"messages": [("user", text)]})
  answer = masker.restore(result["messages"][-1].text, result["messages"])

What it does not do: look at tool definitions or a message's name field, find what the patterns miss (names, most addresses, numbers said in words),
turn "asha at example dot com" into a working address for your tool, or clean your own database.
The saved conversation keeps the real values, because that is where they are looked up again.
"""
import hashlib
import hmac
import re
import secrets

from langchain.agents.middleware import AgentMiddleware

WORD = r"[A-Za-z0-9._%+-]+"
# Checked in this order. Wide on purpose: a tool you list gets the original back, needed or not.
PATTERNS = [
    ("EMAIL", rf"(?<![A-Za-z0-9._%+-]){WORD}\s?@\s?(?:[A-Za-z0-9-]+\.)+[A-Za-z]{{2,}}"),
    ("EMAIL", rf"(?i)(?<![A-Za-z0-9._%+-]){WORD}(?: dot {WORD}){{0,3}} at [A-Za-z0-9-]+(?: dot [A-Za-z0-9-]+){{1,3}}"),
    ("CARD", r"(?<!\d)\d(?:[ .-]{0,2}\d){12,18}(?!\d)"),
    ("NUMBER", r"(?<!\d)\+?\d(?:[ .()-]{0,2}\d){9,11}(?!\d)"),          # phone numbers, Aadhaar
    ("PAN", r"(?<![A-Za-z0-9])[A-Z]{5}\d{4}[A-Z](?![A-Za-z0-9])"),      # Indian tax ID
]


class Placeholders(AgentMiddleware):
    def __init__(self, patterns, restore_for=(), key=None):
        """key: 32 random bytes from your secret store. Without it, a restart changes the placeholders."""
        super().__init__()
        self.patterns = [(kind, re.compile(p) if isinstance(p, str) else p) for kind, p in patterns]
        self.restore_for, self.key = set(restore_for), key or secrets.token_bytes(32)

    def label(self, kind, value):
        digest = hmac.new(self.key, f"{kind}:{value}".encode(), hashlib.sha256).digest()
        return f"<{kind}_{''.join(chr(97 + b % 16) for b in digest[:12])}>"      # letters only

    def walk(self, node, change):
        if isinstance(node, str):
            return change(node)
        if isinstance(node, dict):
            return {self.walk(k, change): self.walk(v, change) for k, v in node.items()}
        if isinstance(node, list):
            return [self.walk(v, change) for v in node]
        if isinstance(node, (int, float)) and not isinstance(node, bool):      # a card sent as a JSON number
            changed = change(str(node))
            return node if changed == str(node) else changed
        return node

    def hide(self, text, found=None):
        for kind, pattern in self.patterns:
            def swap(match, kind=kind):
                label = self.label(kind, match.group())
                if found is not None:
                    found[label] = match.group()
                return label
            text = pattern.sub(swap, text)
        return text

    def hide_message(self, message, found=None):
        def change(text):
            return self.hide(text, found)
        # additional_kwargs too: some providers keep a raw copy of the arguments there
        update = {name: self.walk(getattr(message, name), change) for name in ("content", "additional_kwargs")}
        for name in ("tool_calls", "invalid_tool_calls"):
            if getattr(message, name, None):
                update[name] = [{**call, "args": self.walk(call["args"], change)} for call in getattr(message, name)]
        return message.model_copy(update=update)

    def restore(self, value, messages):
        """Put real values back, but only values that are in this conversation."""
        found = {}
        for message in messages:
            self.hide_message(message, found)

        def change(text):
            return re.sub(r"<[A-Z_]+_[a-p]{12}>", lambda m: found.get(m.group(), m.group()), text)
        return self.walk(value, change)

    def _masked(self, request):
        system = request.system_message
        return request.override(messages=[self.hide_message(m) for m in request.messages],
                                system_message=system and self.hide_message(system))

    def _restored(self, request):
        call = request.tool_call
        if call["name"] not in self.restore_for:
            return request
        return request.override(tool_call={**call, "args": self.restore(call["args"], request.state["messages"])})

    def wrap_model_call(self, request, handler):
        return handler(self._masked(request))

    async def awrap_model_call(self, request, handler):
        return await handler(self._masked(request))

    def wrap_tool_call(self, request, handler):
        return handler(self._restored(request))

    async def awrap_tool_call(self, request, handler):
        return await handler(self._restored(request))

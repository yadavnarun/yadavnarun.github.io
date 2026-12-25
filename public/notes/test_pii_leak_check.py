"""Tests for pii_leak_check.py and pii_placeholders.py.   python test_pii_leak_check.py

The placeholder tests are skipped if langchain and langchain-openai aren't installed."""
import asyncio
import importlib.util
import json
import os
import re
import sys
import unittest
import urllib.error
import urllib.request

os.environ["LANGSMITH_TRACING"] = "false"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pii_leak_check import FORMATS, LeakCheck, call_tool, check_formats, survives  # noqa: E402

HAS_LANGCHAIN = all(importlib.util.find_spec(m) for m in ("langchain", "langchain_openai"))


def post(check, body, path="/chat/completions"):
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    return urllib.request.urlopen(urllib.request.Request(check.url + path, data), timeout=10).read().decode()


def user(text):
    return {"messages": [{"role": "user", "content": text}]}


class Checker(unittest.TestCase):
    def one(self, value, body_for):
        with LeakCheck() as check:
            plant = check.plant("x", value)
            post(check, body_for(plant))
        return check, check.results()[0]

    def test_masked_value_is_clean(self):
        check, result = self.one("asha.rao@example.com", lambda p: user(f"[EMAIL] ({p.tag})"))
        self.assertEqual(result[1], "masked")
        check.assert_clean()

    def test_raw_value_fails(self):
        check, result = self.one("asha.rao@example.com", lambda p: user(p.text))
        self.assertEqual(result, ("x", "LEAKED", ["user message, request 1"]))
        self.assertRaises(AssertionError, check.assert_clean)

    def test_value_that_never_arrived_fails(self):
        check, result = self.one("asha.rao@example.com", lambda p: user("hello"))
        self.assertEqual(result[1], "NOT TESTED")
        self.assertRaises(AssertionError, check.assert_clean)

    def test_no_request_fails(self):
        with LeakCheck() as check:
            check.plant("x", "asha.rao@example.com")
        self.assertRaises(AssertionError, check.assert_clean)

    def test_nothing_planted_fails(self):
        with LeakCheck() as check:
            post(check, user("hello"))
        self.assertRaises(AssertionError, check.assert_clean)

    def test_keys_and_numbers(self):
        for body in ({"metadata": {"4242424242424242": 1}}, {"metadata": {"card": 4242424242424242}}):
            _, result = self.one("4242 4242 4242 4242", lambda p: {**user(p.tag), **body})
            self.assertEqual(result[1], "LEAKED")

    def test_places(self):
        def body(p):
            return {"tools": [{"function": {"description": p.text}}], "metadata": {"who": p.text}, "messages": [
                {"role": "system", "content": p.text}, {"role": "assistant", "content": [{"type": "text", "text": p.text}]},
                call_tool("f", {"deep": [{"er": p.text}]}), {"role": "tool", "content": json.dumps({"a": json.dumps({p.value: 1})})}]}
        _, result = self.one("asha.rao@example.com", body)
        self.assertEqual({place.split(",")[0] for place in result[2]}, {
            "tool definitions", "request.metadata.who", "system prompt", "assistant reply", "tool-call arguments", "tool result"})

    def test_escaped_hindi_inside_arguments(self):
        _, result = self.one("आशा राव", lambda p: {"messages": [call_tool("f", {"name": p.text})]})
        self.assertEqual(result[1], "LEAKED")

    def test_card_sent_as_a_json_number(self):
        _, result = self.one("4242 4242 4242 4242", lambda p: {"messages": [call_tool("f", {"card": 4242424242424242})]})
        self.assertEqual(result[1], "LEAKED")

    def test_other_spellings(self):
        for value, text in (("asha dot rao at example dot com", "to: Asha.Rao@example.com"),
                            ("Asha Rao", "Asha\n  Rao"), ("4242424242424242", "4242.4242 4242-4242"), ("4242 4242 4242 4242", "४२४२ ४२४२ ४२४२ ४२४२")):
            self.assertEqual(survives(value, text), "yes", text)
        self.assertEqual(survives("asha.rao@example.com", "asha.rao@****.com"), "partly")
        self.assertEqual(survives("4242424242424242", "****4242 4242"), "partly")
        self.assertEqual(survives("4242424242424242", "************4242"), "no")
        self.assertEqual(survives("asha.rao@example.com", "asha at home, rao.example"), "no")

    def test_partly_masked_fails(self):
        check, result = self.one("asha.rao@example.com", lambda p: user(f"asha.rao@****.com ({p.tag})"))
        self.assertEqual(result[1], "partly")
        self.assertRaises(AssertionError, check.assert_clean)

    def test_unreadable_request_fails(self):
        for body, path in ((b"\x28\xb5 not json", "/chat/completions"), (b"{}", "/responses")):
            with LeakCheck() as check:
                plant = check.plant("x", "asha.rao@example.com")
                post(check, user(plant.tag))
                self.assertRaises(urllib.error.HTTPError, post, check, body, path)
            self.assertRaises(AssertionError, check.assert_clean)

    def test_too_deep_request_fails(self):
        deep = b'{"messages": ' + b"[" * 200_000 + b"]" * 200_000 + b"}"
        with LeakCheck() as check:
            plant = check.plant("x", "asha.rao@example.com")
            post(check, user(plant.tag))
            self.assertRaises(urllib.error.HTTPError, post, check, deep)
        self.assertRaises(AssertionError, check.assert_clean)

    def test_long_runs_are_quick(self):
        import time
        start = time.monotonic()
        for text in (" " * 1_000_000, "\n" * 1_000_000, "a at " * 200_000, " dot" * 200_000, "1 " * 500_000, "@" * 1_000_000):
            survives("asha.rao@example.com", text)
        self.assertLess(time.monotonic() - start, 20)

    def test_streamed_reply_is_complete(self):
        with LeakCheck(["The address is known."]) as check:
            raw = post(check, {**user("hi"), "stream": True})
        parts = [json.loads(line[6:]) for line in raw.splitlines() if line.startswith("data: {")]
        self.assertEqual("".join(p["choices"][0]["delta"].get("content") or "" for p in parts), "The address is known.")

    def test_formats(self):
        nothing, everything = check_formats(lambda t: t), check_formats(lambda t: "")
        self.assertTrue(all(r[2] in ("GOT THROUGH", "kept") for r in nothing))
        self.assertTrue(all(r[2] in ("caught", "CHANGED") for r in everything))
        self.assertGreater(len(nothing), len(FORMATS))


@unittest.skipUnless(HAS_LANGCHAIN, "langchain not installed")
class PlaceholderMiddleware(unittest.TestCase):
    def run_agent(self, restore_for, use_async=False, stream=False):
        from langchain.agents import create_agent
        from langchain_core.messages import AIMessage, ToolMessage
        from langchain_core.tools import tool
        from langchain_openai import ChatOpenAI
        from pii_placeholders import PATTERNS, Placeholders
        got = []

        @tool
        def send_receipt(to: str) -> str:
            """Send a receipt."""
            got.append(to)
            return f"sent to {to}, copy to {partner.text}"

        def copy(body):
            return call_tool("send_receipt", {"to": re.search(r"to (\S+) ", body["messages"][-1]["content"])[1]})

        def answer(body):
            return "Sent to " + re.search(r"to (\S+),", body["messages"][-1]["content"])[1]
        with LeakCheck([copy, answer]) as check:
            asha, partner = check.plant("user", "asha.rao@example.com"), check.plant("tool result", "meera.iyer@example.com")
            old = check.plant("old arguments", "vikram.shah@example.com")
            boss = check.plant("system prompt", "nisha.pillai@example.com")
            masker = Placeholders(PATTERNS, restore_for=restore_for)
            model = ChatOpenAI(model="fake", base_url=check.url, api_key="dummy", max_retries=0, use_responses_api=False, streaming=stream)
            agent = create_agent(model, [send_receipt], middleware=[masker], system_prompt=f"Escalate to {boss.text}")
            history = [("user", "hi"), AIMessage("", tool_calls=[{"name": "send_receipt", "args": {"to": old.text}, "id": "c0"}]),
                       ToolMessage("sent", tool_call_id="c0")]
            task = {"messages": [*history, ("user", f"Send it to {asha.text}")]}
            result = asyncio.run(agent.ainvoke(task)) if use_async else agent.invoke(task)
        return check, got, masker, result["messages"]

    def test_model_sees_nothing_and_tool_works(self):
        for use_async, stream in ((False, False), (True, False), (False, True)):
            check, got, masker, messages = self.run_agent({"send_receipt"}, use_async, stream)
            check.assert_clean()
            self.assertEqual(got, ["asha.rao@example.com"])
            self.assertNotIn("asha.rao", messages[-1].text)
            self.assertEqual(masker.restore(messages[-1].text, messages), "Sent to asha.rao@example.com")

    def test_tool_not_on_the_list_gets_the_placeholder(self):
        _, got, _, _ = self.run_agent(set())
        self.assertRegex(got[0], r"^<EMAIL_[a-p]{12}>$")

    def test_numbers_and_keys_in_arguments(self):
        from langchain_core.messages import AIMessage
        from pii_placeholders import PATTERNS, Placeholders
        masker = Placeholders(PATTERNS)
        args = {"card": 4242424242424242, "asha.rao@example.com": True, "count": 3}
        message = AIMessage("", tool_calls=[{"name": "f", "args": args, "id": "c0"}])
        hidden = masker.hide_message(message).tool_calls[0]["args"]
        self.assertNotRegex(str(hidden), "4242|asha")
        self.assertEqual(hidden["count"], 3)
        self.assertEqual(masker.restore(hidden, [message]), {**args, "card": "4242424242424242"})

    def test_long_input_is_quick(self):
        import time
        from pii_placeholders import PATTERNS, Placeholders
        masker, start = Placeholders(PATTERNS), time.monotonic()
        for text in ("a" * 100_000, "1 " * 50_000, "a dot " * 20_000, "a at b dot " * 10_000, "a@" * 50_000, "a@" + "b." * 50_000 + "1"):
            masker.hide(text)
        self.assertLess(time.monotonic() - start, 10)

    def test_placeholder_from_another_conversation_stays_hidden(self):
        from langchain_core.messages import HumanMessage
        from pii_placeholders import PATTERNS, Placeholders
        masker = Placeholders(PATTERNS)
        label = masker.label("EMAIL", "asha.rao@example.com")
        self.assertEqual(masker.restore(label, [HumanMessage("asha.rao@example.com")]), "asha.rao@example.com")
        self.assertEqual(masker.restore(label, [HumanMessage(f"I am {label}")]), label)


if __name__ == "__main__":
    unittest.main()

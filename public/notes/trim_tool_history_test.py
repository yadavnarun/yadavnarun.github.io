#!/usr/bin/env python3
"""Tests for trim_tool_history.py. Put both files in one folder: python3 trim_tool_history_test.py

The last test builds 300 made-up histories per message shape and tries every window size on each.
It judges the result with its own bookkeeping, not with check().
"""
import random
import unittest
from types import SimpleNamespace

from trim_tool_history import check, trim


def render(steps, shape):
    """steps: "u" user, "a" assistant text, or (calls, answered) with two lists of ids."""
    out = []
    for n, s in enumerate(steps):
        if s in ("u", "a"):
            out.append({"role": "user" if s == "u" else "assistant", "content": f"text {n}"})
            continue
        calls, answered = s
        if shape == "chat":
            out.append({"role": "assistant", "content": None, "tool_calls": [
                {"id": c, "type": "function", "function": {"name": "look_up", "arguments": "{}"}} for c in calls]})
            out += [{"role": "tool", "tool_call_id": c, "content": "ok"} for c in answered]
        elif shape == "responses":
            out.append({"type": "reasoning", "id": "rs_" + calls[0], "summary": []})
            out += [{"type": "function_call", "call_id": c, "name": "look_up", "arguments": "{}"} for c in calls]
            out += [{"type": "function_call_output", "call_id": c, "output": "ok"} for c in answered]
        else:
            out.append({"role": "assistant", "content": [
                {"type": "tool_use", "id": c, "name": "look_up", "input": {}} for c in calls]})
            if answered:
                out.append({"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": c, "content": "ok"} for c in answered]})
    return out


SHAPES = ("chat", "responses", "anthropic")
PAIR = ["u", (["a", "b"], ["a", "b"]), "a", "u"]


def kinds(messages):
    return [(p["problem"], p["id"]) for p in check(messages)]


class Check(unittest.TestCase):
    def test_good_history(self):
        for shape in SHAPES:
            self.assertEqual(check(render(PAIR, shape)), [], shape)

    def test_result_without_call(self):
        self.assertEqual(kinds(render(PAIR, "chat")[2:]), [("result without call", "a"), ("result without call", "b")])
        self.assertEqual(kinds(render(PAIR, "anthropic")[2:]), [("result without call", "a"), ("result without call", "b")])
        self.assertEqual(kinds(render(PAIR, "responses")[3:]), [("result without call", "a")])

    def test_one_of_two_calls_unanswered(self):
        for shape in SHAPES:
            self.assertEqual(kinds(render(["u", (["a", "b"], ["a"]), "u"], shape)), [("call without result", "b")], shape)

    def test_message_between_call_and_result(self):
        m = render(["u", (["a"], ["a"])], "chat")
        m.insert(2, {"role": "user", "content": "hello?"})
        self.assertEqual(kinds(m), [("call without result", "a"), ("result without call", "a")])

    def test_same_result_twice(self):
        m = render(["u", (["a"], ["a"])], "chat")
        self.assertEqual(kinds(m + m[-1:]), [("result without call", "a")])

    def test_sdk_objects(self):
        call = SimpleNamespace(type="tool_use", id="a", name="look_up", input={})
        self.assertEqual(kinds([{"role": "user", "content": "x"}, {"role": "assistant", "content": [call]}]),
                         [("call without result", "a")])

    def test_unknown_things_are_not_waved_through(self):
        langchain = SimpleNamespace(type="ai", content="", tool_calls=[{"name": "look_up", "args": {}, "id": "a"}])
        for thing in ("hello", langchain):
            with self.assertRaises(TypeError):
                check([thing])

    def test_anthropic_text_before_result(self):
        m = render(["u", (["a", "b"], ["a", "b"])], "anthropic")
        m[2]["content"].append({"type": "text", "text": "and now?"})
        self.assertEqual(check(m), [])
        m[2]["content"].insert(1, {"type": "text", "text": "here you go"})
        self.assertEqual(kinds(m), [("result not first in its message", "b")])

    def test_openai_shell_and_async_calls(self):
        shell = [{"type": "shell_call", "call_id": "s"}, {"type": "shell_call_output", "call_id": "s"}]
        self.assertEqual(kinds(shell), [])
        self.assertEqual(kinds(shell[1:]), [("result without call", "s")])
        m = render(["u", (["a"], ["a"])], "responses")
        m[2]["async"] = True
        m.insert(3, {"role": "user", "content": "meanwhile"})
        self.assertEqual(kinds(m), [])
        self.assertEqual(kinds(m[:4]), [])                 # still running
        self.assertEqual(kinds(m[3:]), [("result without call", "a")])
        self.assertEqual(trim(m, 1), m)                    # no safe cut between call and late result

    def test_anthropic_late_result(self):
        m = render(["u", (["a"], ["a"]), "a"], "anthropic")
        m[2]["content"][0]["status"] = "running"
        late = {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "a", "content": "done"}]}
        self.assertEqual(check(m + [late]), [])
        self.assertEqual(kinds([late]), [("result without call", "a")])


class Trim(unittest.TestCase):
    def test_refuses_broken_input(self):
        with self.assertRaises(ValueError):
            trim(render(["u", (["a"], [])], "chat"), 1)

    def test_long_turn_keeps_the_question(self):
        m = render(["u", "a", "u", (["a"], ["a"]), (["b"], ["b"]), (["c"], ["c"])], "chat")
        self.assertEqual(trim(m, 5), [m[2]] + m[5:])       # question + the last two steps

    def test_keeps_as_many_turns_as_fit(self):
        m = render(["u", "a", "u", (["a"], ["a"]), "a", "u"], "chat")
        self.assertEqual(trim(m, 5), m[2:])
        self.assertEqual(trim(m, 4), m[-1:])

    def test_late_result_keeps_its_call(self):
        m = render(["u", (["a"], ["a"]), "a", "u", "a"], "anthropic")
        m[2]["content"][0]["status"] = "running"
        m.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": "a", "content": "done"}]})
        for limit in range(len(m) + 1):
            self.assertEqual(check(trim(m, limit)), [], limit)

    def test_system_message_stays(self):
        m = [{"role": "system", "content": "be nice"}] + render(PAIR, "chat")
        self.assertEqual(trim(m, 1), [m[0], m[-1]])

    def test_own_size_function(self):
        m = render(["u", "a", "u", "a", "u"], "chat")
        self.assertEqual(trim(m, 12, size=lambda ms: sum(len(x["content"]) for x in ms)), m[-1:])

    def test_every_window_on_random_histories(self):
        rng, windows = random.Random(7), 0
        for shape in SHAPES:
            for _ in range(300):
                steps, n = [], 0
                for _ in range(rng.randint(1, 5)):
                    steps.append("u")
                    for _ in range(rng.randint(0, 4)):
                        ids = [f"c{n + k}" for k in range(rng.randint(1, 3))]
                        n += len(ids)
                        steps.append((ids, rng.sample(ids, len(ids))))
                    if rng.random() < .8:
                        steps.append("a")
                m = render(steps, shape)
                groups = [set(s[0]) for s in steps if isinstance(s, tuple)]
                question = [x for x in m if x.get("role") == "user" and isinstance(x["content"], str)][-1]
                for limit in range(len(m) + 1):
                    got, windows = trim(m, limit), windows + 1
                    text = str(got)
                    here = lambda c, *forms: any(f % c in text for f in forms)
                    for g in groups:
                        calls = {c for c in g if here(c, "'id': '%s'", "'function_call', 'call_id': '%s'")}
                        results = {c for c in g if here(c, "'tool_call_id': '%s'", "'tool_use_id': '%s'",
                                                       "'function_call_output', 'call_id': '%s'")}
                        self.assertIn(calls, (set(), g))   # all parallel calls or none
                        self.assertEqual(calls, results)
                        if shape == "responses" and calls:
                            self.assertTrue(any(f"'rs_{c}'" in text for c in g))
                    self.assertIn(question, got)
                    self.assertIs(got[-1], m[-1])
                    places = [next(i for i, x in enumerate(m) if x is y) for y in got]
                    self.assertEqual(places, sorted(set(places)))
                    if len(got) > limit:                   # allowed only for question + one step
                        self.assertLessEqual(sum(x.get("role") == "assistant" for x in got), 1)
        print(f"{windows} windows tried")


if __name__ == "__main__":
    unittest.main()

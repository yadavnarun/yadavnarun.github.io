"""Tests for cached_token_counts.py. Run: python cached_token_counts_test.py

The fixed usage blocks are made up: 1,000 new, 8,000 read, 500 written. If cached-token-usage-table.py
is in the same folder, the real objects of every library you have installed are checked too.
"""
import importlib.util
import os
import pathlib
import sys
import unittest

from cached_token_counts import InputTokens, split_input

RAW_ANTHROPIC = {"input_tokens": 1000, "cache_read_input_tokens": 8000, "cache_creation_input_tokens": 500}
BLOCKS = {
    "anthropic": RAW_ANTHROPIC,
    "openai chat": {"prompt_tokens": 9500, "prompt_tokens_details": {"cached_tokens": 8000, "cache_write_tokens": 500}},
    "openai responses": {"input_tokens": 9500, "input_tokens_details": {"cached_tokens": 8000, "cache_write_tokens": 500}},
    "litellm": {"prompt_tokens": 9500, "prompt_tokens_details": {"cached_tokens": 8000, "cache_creation_tokens": 500},
                "cache_read_input_tokens": 8000, "cache_creation_input_tokens": 500},
    "litellm, details only": {"prompt_tokens": 9500, "prompt_tokens_details": {"cached_tokens": 8000, "cache_creation_tokens": 500}},
    "litellm, top-level names only": {"prompt_tokens": 9500, "cache_read_input_tokens": 8000, "cache_creation_input_tokens": 500},
    "langchain": {"input_tokens": 9500, "input_token_details": {
        "cache_read": 8000, "cache_creation": 0, "ephemeral_5m_input_tokens": 300, "ephemeral_1h_input_tokens": 200}},
    "langchain, streamed": {"input_tokens": 9500, "input_token_details": {"cache_read": 8000, "cache_creation": 500}},
    "langchain, priority tier": {"input_tokens": 9500, "input_token_details": {
        "priority_cache_read": 8000, "priority_cache_creation": 500, "priority": 1500}},
    "pydantic ai": {"input_tokens": 9500, "cache_read_tokens": 8000, "cache_write_tokens": 500, "details": RAW_ANTHROPIC},
    "livekit": {"prompt_tokens": 9500, "prompt_cached_tokens": 8000, "cache_creation_tokens": 500, "cache_read_tokens": 0},
    "livekit session": {"input_tokens": 9500, "input_cached_tokens": 8000, "input_cache_creation_tokens": 500},
}


class Split(unittest.TestCase):
    def test_every_shape_gives_the_same_answer(self):
        for name, block in BLOCKS.items():
            with self.subTest(name):
                counts = split_input(block)
                self.assertEqual((counts.total, counts.new, counts.read, counts.write), (9500, 1000, 8000, 500))

    def test_langchain_sums_that_mix_streamed_calls_or_tiers(self):
        mixed = split_input({"input_tokens": 19000, "input_token_details": {      # one streamed call, one not
            "cache_read": 16000, "cache_creation": 500, "ephemeral_5m_input_tokens": 500, "ephemeral_1h_input_tokens": 0}})
        tiers = split_input({"input_tokens": 19000, "input_token_details": {      # one priority call, one default
            "cache_read": 8000, "cache_creation": 500, "priority_cache_read": 8000, "priority_cache_creation": 500, "priority": 1500}})
        for counts in (mixed, tiers):
            self.assertEqual((counts.total, counts.new, counts.read, counts.write), (19000, 2000, 16000, 1000))

    def test_gemini_adds_tool_tokens_and_reports_no_writes(self):
        counts = split_input({"promptTokenCount": 9500, "cachedContentTokenCount": 8000, "toolUsePromptTokenCount": 700})
        self.assertEqual(counts, InputTokens(10200, 8000, None))
        self.assertEqual(counts.new, 2200)

    def test_gemini_with_more_cached_than_prompt_drops_the_cached_count(self):
        self.assertEqual(split_input({"prompt_token_count": 100, "cached_content_token_count": 900}), InputTokens(100, None, None))

    def test_nothing_cached_is_not_the_same_as_not_reported(self):
        self.assertEqual(split_input({"input_tokens": 9, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}).read, 0)
        self.assertIsNone(split_input({"prompt_tokens": 9, "prompt_tokens_details": None}).read)
        self.assertEqual(split_input({"input_tokens": 9}).total, 9)

    def test_numbers_that_cannot_be_right_raise(self):
        with self.assertRaises(ValueError):             # an Anthropic total under an OpenAI name
            split_input({"prompt_tokens": 1000, "prompt_tokens_details": {"cached_tokens": 8000}})
        with self.assertRaises(ValueError):
            split_input(None)
        with self.assertRaises(ValueError):
            split_input({"tokens": 5})

    def test_adding_requests(self):
        both = split_input(RAW_ANTHROPIC) + split_input(
            {"input_tokens": 300, "cache_read_input_tokens": 8500, "cache_creation_input_tokens": 1200})
        self.assertEqual((both.total, both.new, both.read, both.write), (19500, 1300, 16500, 1700))
        self.assertIsNone((InputTokens(5, 1, None) + InputTokens(5, 1, None)).write)


class Installed(unittest.TestCase):
    def test_real_objects(self):
        path = pathlib.Path(__file__).with_name("cached-token-usage-table.py")
        if not path.exists():
            self.skipTest("cached-token-usage-table.py isn't here")
        spec = importlib.util.spec_from_file_location("usage_table", path)
        table = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(table)
        checked = 0
        for part, library, api, needs, function in table.TESTS:
            if part != "one" or table.missing(needs):
                continue
            for stream in (False, True):
                usage, _ = function(stream)
                if usage is table.SKIP:
                    continue
                with self.subTest(f"{library}, {api}, stream={stream}"):
                    counts = split_input(usage)
                    write = 0 if api == "Gemini" else 500           # Gemini reports no writes, so they count as new
                    self.assertEqual((counts.total, counts.read, counts.write or 0), (9500, 8000, write))
                    checked += 1
        print(f"checked {checked} real usage objects", file=sys.stderr)


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    sys.stderr.flush()
    os._exit(not result.wasSuccessful())                            # some libraries leave threads behind

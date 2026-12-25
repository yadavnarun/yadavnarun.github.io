---
name: Escaped tool results
kind: Experiment
short: Python's json.dumps turns non-English text into escape codes, and the model pays for every one. Measured in 21 languages, with the framework code paths that still do it.
metaTitle: ensure_ascii=False: Cut Tool Result Tokens up to 7x
metaDesc: json.dumps escapes Hindi, Arabic or Russian text and your tool results grow 5x to 7x in tokens. 21 languages measured, plus which frameworks do it.
h1: json.dumps makes non-English tool results up to 7x bigger
published: 2026-12-26
updated: 2026-12-26
order: 19
group: Engineering
services: llm-application-development, ai-automation
related: hindi-text-breaks-python-search-libraries, llm-stream-cut-off-no-error, llm-failover-lost-tool-calls, mcp-tool-result-too-large-1048576-byte-limit, input-tokens-include-cached-tokens-by-sdk, agent-tool-return-value-python-repr-instead-of-json, no-low-surrogate-in-string-surrogates-not-allowed-llm-api
---

If your tool returns `json.dumps(result)`, every non-ASCII character (Hindi, Cyrillic, é, emoji) reaches the model as an escape code like `\u0915`. In OpenAI's `o200k_base` tokenizer, the same search result cost 5.8x more tokens in Hindi, 6.9x in Russian, 4.8x in Arabic and 2.8x in Chinese. English barely moved. The fix is `json.dumps(result, ensure_ascii=False)`. Some agent frameworks also escape for you, so check those paths too.

## Tokens by language

I took the 30 articles of the Universal Declaration of Human Rights in 21 languages and put them in an ordinary search result: 30 rows with English keys, an id, a score, a date, a URL, a title and a snippet. Then I counted it with `ensure_ascii=False` and with the default. The tokenizer is `o200k_base`, which tiktoken also picks for `gpt-5`.

^ One tool result, 30 rows, o200k_base (tiktoken 0.14.0). "Text only" is the same articles without the English keys, ids and URLs.
| Language | Raw tokens | Escaped tokens | Whole result | Text only |
|---|---|---|---|---|
| Arabic | 3,701 | 17,907 | 4.8x | 8.3x |
| Bengali | 4,457 | 25,760 | 5.8x | 8.8x |
| Chinese (simplified) | 3,543 | 9,785 | 2.8x | 4.3x |
| English | 3,358 | 3,368 | 1.0x | 1.0x |
| French | 3,849 | 5,356 | 1.4x | 1.7x |
| German | 3,799 | 4,403 | 1.2x | 1.3x |
| Greek | 5,291 | 33,556 | 6.3x | 9.3x |
| Hebrew | 4,030 | 20,267 | 5.0x | 8.2x |
| Hindi | 4,325 | 25,112 | 5.8x | 9.2x |
| Japanese | 4,724 | 12,717 | 2.7x | 3.6x |
| Korean | 3,968 | 11,666 | 2.9x | 4.5x |
| Polish | 4,597 | 6,102 | 1.3x | 1.5x |
| Russian | 3,983 | 27,545 | 6.9x | 11.7x |
| Spanish | 3,701 | 4,551 | 1.2x | 1.4x |
| Tamil | 5,471 | 40,751 | 7.4x | 10.6x |
| Telugu | 6,048 | 37,605 | 6.2x | 8.5x |
| Thai | 4,822 | 31,764 | 6.6x | 9.7x |
| Turkish | 4,163 | 6,325 | 1.5x | 1.9x |
| Ukrainian | 4,582 | 25,038 | 5.5x | 8.4x |
| Urdu | 4,271 | 22,779 | 5.3x | 8.5x |
| Vietnamese | 4,209 | 13,115 | 3.1x | 4.7x |

Your number depends on the mix. A result full of ids and prices loses little. One that's mostly customer messages or documents gets close to "text only". Single articles vary as well: Russian went from 8.8x to 14.5x.

Look at Vietnamese. It uses the Latin alphabet, and it still got hit harder than Chinese.

## Why Russian loses more than Chinese

An escaped character has a nearly fixed price. I counted every letter in a few scripts:

^ Tokens for one escaped character, o200k_base
| Script | Average | Range |
|---|---|---|
| Arabic letters | 3.0 | 3 |
| Chinese characters | 3.6 | 3 to 5 |
| Cyrillic letters | 3.0 | 3 |
| Devanagari (Hindi) | 3.0 | 3 |
| Hangul syllables | 3.5 | 2 to 5 |
| Tamil | 4.1 | 3 to 5 |
| Thai | 4.3 | 4 to 5 |

`\u0915` becomes three pieces: `\u`, `091`, `5`. The tokenizer can't merge letters into words anymore, so you pay per letter. The Hindi word कल is one token raw and six escaped. Russian words are long and usually cheap when raw, so they have the most to lose. A Chinese word is only a character or two.

This also cancels out better tokenizers. I ran the same data through the older `cl100k_base`:

^ The same tool result, older and newer OpenAI tokenizer
| Language | Raw, cl100k_base | Raw, o200k_base | Escaped, cl100k_base | Escaped, o200k_base |
|---|---|---|---|---|
| Hindi | 10,477 | 4,325 | 25,112 | 25,112 |
| Russian | 5,874 | 3,983 | 27,545 | 27,545 |
| Tamil | 16,850 | 5,471 | 40,292 | 40,751 |

The newer one cut raw Hindi by more than half. Escaped Hindi costs exactly what it did before.

## Which frameworks escape by default

First, a string passes straight through. I returned `json.dumps(data)` from a tool in LangChain, the OpenAI Agents SDK and Pydantic AI, pointed each at a fake server on my laptop, and read the request. All three sent my escapes to the model untouched. They can't know you didn't want them.

And that call is easy to copy. OpenAI's [function calling guide](https://developers.openai.com/api/docs/guides/function-calling) has `"output": json.dumps(result)` in its Python example (read on 24 December 2026).

If you return a dict instead, it depends on the path:

^ What the model gets when the framework does the converting. Checked 24 December 2026
| Framework | Path | Model sees | Checked |
|---|---|---|---|
| AutoGen 0.7.5 | Tool returns a Pydantic model | **Escaped** | Read, [`_base.py` line 171](https://github.com/microsoft/autogen/blob/python-v0.7.5/python/packages/autogen-core/src/autogen_core/tools/_base.py#L171) |
| AutoGen 0.7.5 | MCP tool adapter | **Escaped** | Read, [`mcp/_base.py` line 190](https://github.com/microsoft/autogen/blob/python-v0.7.5/python/packages/autogen-ext/src/autogen_ext/tools/mcp/_base.py#L190) |
| Google ADK 2.17.1 | Tool result through its LiteLLM model class | Readable | Read, [`lite_llm.py` line 1502](https://github.com/google/adk-python/blob/v2.17.1/src/google/adk/models/lite_llm.py#L1502) |
| LangChain 1.7.1 (core 1.9.6) | Tool returns a dict, `create_agent` | Readable | Ran, [`tools/base.py` line 1482](https://github.com/langchain-ai/langchain/blob/langchain-core%3D%3D1.9.6/libs/core/langchain_core/tools/base.py#L1482) |
| LangChain core 1.9.6 | `convert_to_openai_messages` with a `json` block | **Escaped** | Ran, [`messages/utils.py` line 1954](https://github.com/langchain-ai/langchain/blob/langchain-core%3D%3D1.9.6/libs/core/langchain_core/messages/utils.py#L1954) |
| langchain-deepseek 1.2.1 | Tool result is a list of blocks | **Escaped** | Read, [`chat_models.py` line 390](https://github.com/langchain-ai/langchain/blob/langchain-deepseek%3D%3D1.2.1/libs/partners/deepseek/langchain_deepseek/chat_models.py#L390) |
| LiveKit Agents 1.9.7 | Tool returns a dict | Readable, as a Python dict | Read, [`llm/utils.py` line 1023](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/llm/utils.py#L1023) |
| MCP Python SDK 2.4.1 | Server tool returns a dict | Readable | Ran, [`func_metadata.py` line 712](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/server/mcpserver/utilities/func_metadata.py#L712) |
| Microsoft Agent Framework 1.29.0 | Tool returns a dict | **Escaped** | Read, [`_tools.py` line 2033](https://github.com/microsoft/agent-framework/blob/python-1.29.0/python/packages/core/agent_framework/_tools.py#L2033) |
| Microsoft Agent Framework 1.29.0 | MCP structured content | **Escaped** | Read, [`_mcp.py` line 1802](https://github.com/microsoft/agent-framework/blob/python-1.29.0/python/packages/core/agent_framework/_mcp.py#L1802) |
| OpenAI Agents SDK 0.30.0 | Tool returns a dict | Readable, as a Python dict | Ran |
| OpenAI Agents SDK 0.30.0 | MCP with `use_structured_content=True` | Readable | Ran, [`mcp/util.py` line 1149](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/mcp/util.py#L1149) |
| Pydantic AI 2.84.0 | Tool returns a dict | Readable | Ran |

"As a Python dict" means `str(result)`, so the model sees single quotes and `None`. Cheap in tokens, but it isn't JSON.

These paths move. The OpenAI Agents SDK escaped MCP structured content in 0.26.2, until [an issue in December](https://github.com/openai/openai-agents-python/issues/6390) got it fixed. The [langchain-deepseek one](https://github.com/langchain-ai/langchain/issues/41609) is still open. Its reporter measured it on the real DeepSeek API: 104 tokens for a Chinese tool result as plain text, 591 the way the package sends it.

Python isn't the only one. .NET's `System.Text.Json` [escapes all non-ASCII characters by default](https://learn.microsoft.com/en-us/dotnet/standard/serialization/system-text-json/character-encoding), and so does PHP's `json_encode` [without `JSON_UNESCAPED_UNICODE`](https://www.php.net/manual/en/json.constants.php). JavaScript's `JSON.stringify` left my Hindi alone. So if your tool passes on the raw body of somebody's API, the escapes can come from there.

## Find it in your own requests

Don't grep the raw HTTP body. It's JSON too, so it may contain escapes that are gone once the server parses it. Those are free. The expensive ones are still there after parsing:

```text the same city in two request bodies
{"content": "\u0926\u093f..."}                  parses to  दि...       fine
{"content": "{\"city\": \"\\u0926\\u093f..."}   parses to  \u0926...   you pay
```

[find-escaped-text.py](/notes/find-escaped-text.py) parses the body first, then walks every string in it, so the provider's format doesn't matter. Save one real request as JSON and run it. It exits with 1 when it finds something, so it works in a test.

```text python find-escaped-text.py --demo, with tiktoken installed
$.messages[0].content
  25 escapes, 199 -> 73 chars, 99 -> 30 tokens
  {"order": "A-1042", "status": "रास्ते में", "note": "Оставить у двери 
1 string(s) with escaped text
```

Look at the characters as well. Each escaped one takes six, so if you cut tool results at 10,000 characters, about 2,000 characters of my Hindi text fit (spaces don't grow). The model then answers from a fifth of what you meant to send.

## The fix, and how it can crash

For your own tools it's one argument:

```python
return json.dumps(result, ensure_ascii=False)
```

There's one trap. Half an emoji, usually left over from cutting a string in the wrong place, is legal as an escape and illegal as UTF-8. With the default, the OpenAI Python client (3.76.1) sent it fine. With `ensure_ascii=False`, it raised `UnicodeEncodeError: surrogates not allowed` before anything left. So one broken character in one customer's message can kill the turn. [What each LLM client does with half an emoji](/notes/no-low-surrogate-in-string-surrogates-not-allowed-llm-api) has the full table and a repair script for saved chats.

This version survives that, and also cleans up a JSON string that arrives already escaped. It only unpacks the outer layer, so JSON inside JSON keeps its escapes:

```python use it on whatever your tool is about to return
import json

def for_model(value):
    if isinstance(value, str) and "\\u" in value:
        try:
            value = json.loads(value)
        except ValueError:
            pass                      # not JSON, keep the string
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, default=str)
    return value.encode("utf-8", "replace").decode("utf-8")   # half an emoji becomes "?"
```

When it unpacks a JSON string it rewrites the numbers, so `1.10` comes out as `1.1`. If exact formatting matters, keep those values as strings.

For the escaped paths in the table:

- **AutoGen:** return a string from your function tools. For a Pydantic model that's `for_model(result.model_dump(mode="json"))`. For the MCP adapter I didn't find a setting in the code I read.
- **langchain-deepseek:** give `ToolMessage` a plain string as content, not a list of blocks.
- **LangChain `json` blocks:** turn them into `text` blocks yourself first.
- **Microsoft Agent Framework:** return a string, which passes through, or give the tool a `result_parser`. For MCP, `tool_result_content="content_only"` uses the server's own text instead of the structured copy. Check that the text has everything you need.
- **OpenAI Agents SDK:** upgrade if you use MCP structured content.

Then add one non-English row to your tool tests and assert that `\u` isn't in the parsed request. With English test data, this bug is invisible.

## What I didn't check

- **Claude and Gemini.** These counts are for two OpenAI tokenizers. Claude has a [token counting endpoint](https://platform.claude.com/docs/en/build-with-claude/token-counting) that takes the same input as a real request and returns an estimate. Send both versions of one result and compare.
- **Answer quality.** I only counted. Whether a model understands escaped Hindi worse, I don't know.
- **What a provider does after it gets your request.** In a [forum thread from February 2026](https://community.openai.com/t/massive-token-overestimation-in-multiple-tool-calls-due-to-internal-unicode-escaping/1375117), a developer was billed 39,235 tokens for three Korean tool results where about 3,300 were expected, and blamed escaping on OpenAI's side. On 12 March OpenAI support replied there that a fix was deployed. I made no API calls, so I can't confirm it. To test it, compare the reported input tokens for one tool result and for two.
- **Everyday text.** The Declaration is formal legal prose. Chats and product names will give other ratios. I normalized the text to NFC, because part of the Vietnamese file stored accents as separate characters.
- **The rows marked "Read".** I followed the code at that release and didn't run it.

[escape-cost-by-language.py](/notes/escape-cost-by-language.py) reproduces the token tables: `uv run --with tiktoken escape-cost-by-language.py`. It reads the translations from a pinned GitHub commit and saves none of them.

## Quick answers

### Is ensure_ascii=False still valid JSON?

Yes. JSON allows non-ASCII characters directly in strings, and both versions parse to the same data. Just make sure the text is sent as UTF-8, which the OpenAI client does for you.

### Do emojis have the same problem?

Yes. An emoji like 😀 is one token raw and seven escaped in `o200k_base`, because it turns into two escape codes.

### Does this affect tool arguments and prompts too?

It affects any JSON you put inside a string: retrieved documents, examples in a system prompt, old tool arguments in the history. The checker looks at all of them.

## Sources

- [Python docs: json, ensure_ascii](https://docs.python.org/3/library/json.html)
- [tiktoken](https://github.com/openai/tiktoken)
- [UDHR translations in XML](https://github.com/eric-muller/udhr)
- [OpenAI docs: function calling](https://developers.openai.com/api/docs/guides/function-calling)
- [openai-agents-python issue 6390: escaped text in MCP results and as_tool](https://github.com/openai/openai-agents-python/issues/6390)
- [LangChain issue 41609: list-form tool results in langchain-deepseek](https://github.com/langchain-ai/langchain/issues/41609)
- [OpenAI forum: token overestimation with multiple tool calls](https://community.openai.com/t/massive-token-overestimation-in-multiple-tool-calls-due-to-internal-unicode-escaping/1375117)
- [Microsoft: character encoding in System.Text.Json](https://learn.microsoft.com/en-us/dotnet/standard/serialization/system-text-json/character-encoding)
- [PHP manual: JSON constants](https://www.php.net/manual/en/json.constants.php)
- [Claude docs: token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting)

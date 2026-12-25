---
name: Half an emoji in the prompt
kind: Debugging
short: One emoji cut in half is a local crash in some LLM clients and a server 400 in others. What each one does, and a script that finds and repairs the message in a saved chat.
metaTitle: No Low Surrogate in String: Fix the LLM API 400 Error
metaDesc: One-line fix for no low surrogate in string and surrogates not allowed. What 13 LLM clients do with half an emoji, plus a chat repair script.
h1: No low surrogate in string, surrogates not allowed: half an emoji broke your LLM call
published: 2026-12-26
updated: 2026-12-26
order: 95
group: Engineering
services: llm-application-development
related: json-dumps-unicode-tool-result-tokens, trim-chat-history-tool-use-without-tool-result, llm-stream-cut-off-no-error
---

Your messages contain half an emoji. Something cut a string between the two units that make up one character, and the leftover (a lone surrogate) isn't valid Unicode. Most Python SDKs crash on it before sending, with `surrogates not allowed`. OpenAI's Node SDK, google-genai and LiteLLM's `completion()` for Claude send it, and a strict server answers 400, `no low surrogate in string`. Replace the half with `�` right before the request, then repair the saved chat.

```python Python, for messages that are plain dicts and lists
messages = json.loads(json.dumps(messages, ensure_ascii=False)
                      .encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace"))
```

```js JavaScript, Node 20 or newer
messages = JSON.parse(JSON.stringify(messages, (k, v) => typeof v === "string" ? v.toWellFormed() : v));
```

Whole emoji survive both. The JavaScript line cleans values and leaves object keys alone.

Do the same to the system prompt if you pass it separately. The usual Python advice, `.encode("utf-8", "replace")`, also stops the crash, but it turns two halves that belong together into `??`. The UTF-16 round trip joins them back into the emoji.

## Same half, two different errors

I put half of 😀 into a small made-up tool-calling chat and sent it to a fake server on my laptop. I tried both halves (`\ud83d` is the first, `\ude00` the second) in four places: user message, system prompt, tool result, tool call arguments. That's eight requests per row, two for embeddings. The place and the half never changed whether something was sent.

^ What each client does with half an emoji. Run on 26 December 2026 unless the row says read
| Client | Half an emoji | Error you get | Reached the server |
|---|---|---|---|
| anthropic 2.25.0, Python | raises locally | `UnicodeEncodeError` | no |
| @anthropic-ai/sdk 1.25.0, Node (read, not run) | should send the escaped half | whatever the server says | should |
| boto3 1.45.8, Bedrock `converse` | sends the escaped half | whatever the server says | yes |
| google-genai 3.12.0, Python | sends the escaped half | whatever the server says | yes |
| huggingface_hub 2.8.0 | raises locally | `UnicodeEncodeError` | no |
| instructor 1.18.0, on openai | raises locally | **`InstructorRetryException`** | no |
| langchain-anthropic 1.9.3 | raises locally | `UnicodeEncodeError` | no |
| langchain-openai 1.8.11 | raises locally | `UnicodeEncodeError` | no |
| litellm 1.115.0, `anthropic/`: `completion`, or either call with `stream=True` | sends the escaped half | whatever the server says | yes |
| litellm 1.115.0, `anthropic/`: `acompletion` without streaming | raises locally | **`InternalServerError`, status 500** | no |
| litellm 1.115.0, `openai/` model | raises locally | **`InternalServerError`, status 500** | no |
| livekit-agents 1.9.7, `inference.LLM` | raises locally | **`APIConnectionError`** | no |
| openai 3.76.1, Python: chat, Responses, embeddings | raises locally | `UnicodeEncodeError` | no |
| openai 6.49.0, Node: chat, Responses | sends the escaped half | whatever the server says | yes |
| openai-agents 0.30.0: chat, Responses | raises locally | `UnicodeEncodeError` | no |
| pydantic-ai 2.84.0: Anthropic, OpenAI chat | raises locally | `UnicodeEncodeError`, or `PydanticSerializationError` for tool arguments on OpenAI | no |

The bold rows are the nasty ones. LiteLLM calls it a 500, LiveKit calls it a connection problem, and no request ever left. If you retry or fail over on those, you'll do it for a bug in your own string. Look at the cause underneath the exception.

These are the bytes that arrived, between two markers I put around the half:

```text raw bytes at the fake server
openai Node, high half         AA\ud83dZZ              an escape, plain ASCII
google-genai, low half         AA\ude00ZZ
openai Node, whole emoji       AA\xf0\x9f\x98\x80ZZ    real UTF-8
fetch(), body not from JSON    AA\xef\xbf\xbdZZ        U+FFFD, the replacement character
```

No SDK sent a replacement character. Only Node's `fetch` did, when I gave it a plain string that hadn't been through `JSON.stringify`.

## Why they split

It comes down to how the client writes JSON. `json.dumps` escapes everything that isn't ASCII by default, so the half becomes six harmless letters, `\ud83d`, and goes out. The openai and anthropic Python SDKs use `ensure_ascii=False` and then encode to UTF-8, which has no way to write half a character. Plain `requests.post(json=...)` sent the half, `httpx.post(json=...)` raised, for the same reason. LiteLLM does both for Claude: `json.dumps` for `completion()` and streams, `json=` for a plain `acompletion()`. So the same string is a server 400 in your sync code and a local "500" in your async code. In JavaScript, `JSON.stringify` [writes lone surrogates as escapes](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/stringify).

Is that escape valid JSON? The grammar allows it, and [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html#section-8.2) calls what the receiver does with it "unpredictable". So a strict server may refuse it and a relaxed one may not.

## What the server's wording tells you

I made no real API calls. These errors come from public issues, all about Anthropic's API:

- [`no low surrogate in string: line 1 column 410559 (char 410558)`](https://github.com/anthropics/claude-code/issues/1709)
- [`invalid high surrogate in string: line 1 column 411126 (char 411125)`](https://github.com/anthropics/claude-code/issues/44230)
- [`str is not valid UTF-8: surrogates not allowed: line 1 column 1 (char 0)`](https://github.com/anthropics/claude-code/issues/64777)

I don't know which parser runs there. But two parsers on my disk use familiar words, so I fed them the same broken bodies:

^ Which broken body gives which message. meteorjson 3.13.0 is a fork of orjson, jiter is 0.18.0
| In the body | meteorjson | jiter |
|---|---|---|
| `\ud83d` with no second half | `no low surrogate in string` | `unexpected end of hex escape` |
| `\ude00` alone | `invalid high surrogate in string` | `lone leading surrogate in hex escape` |
| `\ud83d\ud83d` | `invalid low surrogate in string` | `lone leading surrogate in hex escape` |
| Any bytes that aren't UTF-8: the half as raw `ED A0 BD`, a Latin-1 `é`, an emoji cut between its bytes | `str is not valid UTF-8: surrogates not allowed` at char 0 | `invalid unicode code point` |

If the server works like the first column, the `char 0` version means the body isn't valid UTF-8, and the cause may not be an emoji at all. Check how the body gets encoded before you hunt for a half. That's my inference, but it would explain why that error never gives you a position.

As for other providers: [one reporter](https://github.com/langchain-ai/deepagentsjs/issues/631) says OpenAI accepts the same content that Anthropic rejects. I didn't check. If it's true, a fallback between the two hides the bug.

## Where the half comes from

JavaScript strings count UTF-16 units, and most emoji take two. Any cut by index can land in the middle:

```text each line is a real run
JS  "Thanks 😀 see you".slice(0, 8)                 "Thanks \ud83d"
JS  "Thanks 😀 see you".substring(8)                "\ude00 see you"
JS  chunker, .match(/[^]{1,8}/g)                    ["Thanks \ud83d", "\ude00 see yo", "u"]
JS  preview helper, s.slice(0, max - 1) + "…"       "Thanks \ud83d…"
Py  "Thanks 😀 see you"[:8]                         fine, Python counts whole characters
Py  json.loads('"Thanks \\ud83d"')                  'Thanks \ud83d', no complaint
Py  os.fsdecode(b"caf\xe9.txt")                     'caf\udce9.txt'
```

**`json.loads` lets it in.** A JavaScript service cuts the text, your Python service parses it without an error, and the crash comes later, in the SDK. The [Python docs](https://docs.python.org/3/library/json.html#character-encodings) say it accepts these by default.

**A half can be no emoji at all.** Python keeps undecodable bytes in file names as lone surrogates from `\udc80` to `\udcff`. An old Latin-1 file name in a tool result gives you the same crash. There you can get the byte back: `name.encode("utf-8", "surrogateescape").decode("latin-1")`.

**Streams split pairs too.** If a server sends `"\ud83d"` in one delta and `"\ude00"` in the next, JavaScript joins them into 😀. Python doesn't: you get a string of two halves that can't be encoded. If the stream dies between the two, both languages save a half. A raw UTF-8 emoji split between network chunks is a different bug: decoding each chunk separately gave me `���`, which is ugly but sends fine.

For cutting in JavaScript, this never splits a pair and never gets longer than `max`. I tried every cut position in four strings:

```js
const cut = (s, max) => s.slice(0, max).replace(/[\ud800-\udbff]$/, "");
```

It can still cut a family emoji between two people, which is valid text with fewer people in it. If humans read the result, use `Intl.Segmenter`. [This post](https://get-alfred.ai/engineering/unexpected-end-of-hex-escape-cutting-text-safely-for-llm-apis) goes deeper on safe cutting and how to test for it.

## Why every later turn fails

A chat API gets the whole history on every call. I ran a six-turn chat with the half in turn 3, against a fake server with the strict parser:

```text LiteLLM completion(), anthropic/ model
turn 1  ok
turn 2  ok
turn 3  400  no low surrogate in string: line 1 column 365 (char 364)
turn 4  400  no low surrogate in string: line 1 column 365 (char 364)
turn 5  400  no low surrogate in string: line 1 column 365 (char 364)
turn 6  400  no low surrogate in string: line 1 column 365 (char 364)
```

The OpenAI Python SDK did the same with a local crash from turn 3 on. With the one-line fix, all six turns worked in both. Retrying can't help, and neither can a new user message.

The `char` number is a position in the request body, not in your saved file. If you logged the body, `body[max(0, char - 40):char + 10]` on the decoded text shows the spot. Otherwise, scan the file.

If it's Claude Code itself that's stuck, update first: [2.1.132](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md) cleans broken sessions when it loads them. A [later report](https://github.com/anthropics/claude-code/issues/69927) on 2.1.170 still got stuck, and [this guide](https://hexisteme.github.io/notes/claude-code-400-no-low-surrogate-jsonl-repair.html) covers fixing its transcript by hand.

## Find it and repair the saved chat

Two scripts, same behaviour: [repair-lone-surrogates.py](/notes/repair-lone-surrogates.py) and [repair-lone-surrogates.mjs](/notes/repair-lone-surrogates.mjs). They read `.json` or `.jsonl`, don't care which provider's format it is, and never write to your original. Here on a [made-up chat](/notes/chat-with-half-emoji.json):

```text python3 repair-lone-surrogates.py chat.json repaired.json
$[2].content[0].content[0].text
    char 46, high half \ud83d: " with the neighbour �"
$[3].content[0].text
    char 26, high half \ud83d: "with your neighbour �"
$[3].content[1].text
    char 0, low half \ude00: "� Anything else?"
    if this belongs to the half above, it was U+1F600
$[4].tool_calls[0].function.arguments -> $.note
    char 21, high half \ud83d: "ustomer says thanks �"
4 broken half(s)
Repaired copy: repaired.json
```

The last one hides in JSON inside a string. The request goes through with it, and the half only appears when you parse the arguments.

I ran both on 23 small files (valid emoji, families, flags, nested tool content, broken JSON, wrong encodings) and 6,000 random documents. Both wrote identical copies, and each random document matched a separate simple cleaner. They refuse a file over 200 MB or a single JSON document over 10 MB, and stayed under 2 GB of memory on the worst input I could think of. Lines that aren't valid JSON are reported and copied unchanged.

Stop the app before you swap the file, or it may write the old history back. If your chats are in Postgres, `jsonb` [insists on correct surrogate pairs](https://www.postgresql.org/docs/current/datatype-json.html), so look in `json` and `text` columns.

## What the repair loses

- **The emoji.** A first half fits 1,024 different characters, so nobody can tell you which one it was. You get `�`.
- **A pair split across two strings.** The script tells you what it was, but doesn't join them, because it can't know that they belong together. If they do, fix it by hand.
- **The byte behind a `\udc80` to `\udcff` half,** if it came from a file name. Get it back before you repair.
- **Maybe Claude's old thinking.** On newer models a thinking block is [tied to everything before it](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking), and changing an earlier message can cause a different 400. If the half was rejected right away, no thinking came after it, so I'd expect the repair to be safe. If it sat in old history that used to work, or inside a thinking block, read [Claude's page on that error](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/fix-bound-to-a-different-conversation) first.

## What I didn't check

- **Real APIs.** The table shows what leaves your machine. Whether Gemini or Bedrock rejects the escaped half, I don't know.
- **Anthropic's Node SDK.** It wasn't on my disk. I read [`client.ts`](https://github.com/anthropics/anthropic-sdk-typescript/blob/main/src/client.ts), and it uses `JSON.stringify` like OpenAI's.
- **Other versions and calls.** One version per client, and only the calls in the table. The test scripts are [half-emoji-sdk-matrix.py](/notes/half-emoji-sdk-matrix.py) and [half-emoji-sdk-matrix.mjs](/notes/half-emoji-sdk-matrix.mjs). They send everything to a fake server on your own machine, so run them on your versions.

## Sources

- [Claude Code issue 1709: no low surrogate in string](https://github.com/anthropics/claude-code/issues/1709)
- [Claude Code issue 44230: invalid high surrogate in string](https://github.com/anthropics/claude-code/issues/44230)
- [Claude Code issue 64777: surrogates not allowed](https://github.com/anthropics/claude-code/issues/64777)
- [Claude Code issue 69927: every turn fails after a cut tool output](https://github.com/anthropics/claude-code/issues/69927)
- [Claude Code changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)
- [deepagentsjs issue 631: a line chunker splits emoji](https://github.com/langchain-ai/deepagentsjs/issues/631)
- [RFC 8259, section 8.2](https://www.rfc-editor.org/rfc/rfc8259.html#section-8.2)
- [MDN: String.prototype.toWellFormed()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String/toWellFormed)
- [MDN: JSON.stringify()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/stringify)
- [Python docs: json, character encodings](https://docs.python.org/3/library/json.html#character-encodings)
- [Python docs: codecs error handlers](https://docs.python.org/3/library/codecs.html#error-handlers)
- [PostgreSQL docs: JSON types](https://www.postgresql.org/docs/current/datatype-json.html)
- [Claude docs: preserved thinking](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking)
- [orjson README](https://github.com/ijl/orjson#str)

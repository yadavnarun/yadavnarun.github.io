---
name: The filter that eats the code
kind: Experiment
short: I ran 49 phone replies through the text filters that sit in front of the TTS. Some words vanish, some symbols survive, and the transcript shows neither.
metaTitle: Voice Agent Skips Words or Says "Asterisk": TTS Filters
metaDesc: What LiveKit and Pipecat text filters delete before text to speech, which symbols they leave in, and a test set plus a small filter to fix it.
h1: Why your voice agent skips words or reads symbols aloud
published: 2026-12-25
updated: 2026-12-25
order: 52
group: Engineering
services: voice-ai-agents, llm-application-development
related: voice-agent-sentence-splitter-test, parse-spoken-phone-number-double-triple-hindi, hindi-text-breaks-python-search-libraries
---

If your voice agent skips a word, check the text filter between the LLM and the TTS. It removes Markdown, and some of what it removes was content: a minus sign at the start of a line, the star key in a phone menu, a code in triple backticks. If the agent says "asterisk" or "pipe", the filter is off or missed that symbol. Log the text right before the TTS and you'll see which one you have.

## What I ran

I made up 49 short replies a phone agent could give, wrote down what should be spoken for each, and ran them through two filters. LiveKit's I ran for real, version 1.9.7, with the two filters it [turns on by default](https://docs.livekit.io/agents/multimodality/text/). Pipecat isn't installed here. I read [`strip_markdown` at v1.19.0](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/utils/text/transforms/strip_markdown.py) and ran a copy of its regexes, after checking the copy against 47 of the project's own test cases.

**No speech engine was involved.** I looked at the text a TTS would get. How yours says a leftover `**` depends on the engine.

^ 49 made-up replies, each given whole. The set is full of traps on purpose, so these are not error rates. LiveKit is its default pair of filters, Pipecat is my copy of one opt-in transform.
| Filter | Right | Lost something | Left a symbol in |
|---|---|---|---|
| LiveKit 1.9.7 defaults | 31 | 9 | 9 |
| Pipecat 1.19.0 `strip_markdown`, copy | 31 | 8 | 10 |

Most everyday Markdown came out clean in both: bold totals, headings, dash lists, links, emails with underscores, `Press * to repeat or # to finish` in the middle of a line.

## Failure one: words that vanish

This is the bad one. Nobody hears an error, they hear a wrong sentence.

^ Content that didn't reach the TTS
| In the reply | LiveKit defaults | Pipecat copy |
|---|---|---|
| `- 5 degrees outside right now.` | minus gone | minus gone |
| `> 5 kg costs more.` | "more than" gone | "more than" gone |
| `>5 kg costs more.` | kept | "more than" gone |
| `* to hear this again` and `# to finish`, each on its own line | both keys gone | both keys gone |
| `+ ₹50 refund` and `- ₹20 fee`, each on its own line | both signs gone | both signs gone |
| `[our helpline](tel:+15555550123)` | number gone | number gone |
| A code in triple backticks, on the same line | **code gone** | **code gone** |
| A code in triple backticks, on lines of its own | kept | **code gone** |
| `_guest_` in single backticks | underscores gone | kept |
| `rated 5★` | star gone | kept |
| `Wi-Fi ✓, parking ✗` | both marks gone | kept |

And what comes out, for a few of them:

```text LiveKit 1.9.7, text handed to a fake TTS
'- 5 degrees outside right now.'   ->  '5 degrees outside right now.'
'Wi-Fi ✓, parking ✗.'              ->  'Wi-Fi , parking .'
'The hotel is rated 5★.'           ->  'The hotel is rated 5.'
'Press 1 for sales\n* to hear this again\n# to finish'
                                   ->  'Press 1 for sales\nto hear this again\nto finish'
```

Each one has a boring reason.

- **Line starts are ambiguous.** `- ` is a bullet, `> ` a quote, `# ` a heading. The filter can't know that yours was a minus sign or a key on a phone. `-5 degrees`, without the space, is safe in both.
- **Triple backticks.** LiveKit's rule removes the backticks plus everything stuck to them, because a language name like `python` usually sits there. When a six-digit code sits there, it goes too. Pipecat drops fenced code on purpose, which makes sense for Python and not for a booking code.
- **Single backticks.** LiveKit strips the underscores inside them too. [A fix is open](https://github.com/livekit/agents/pull/9496) since 24 December.
- **Stars and ticks count as emoji.** LiveKit's emoji filter removes [whole Unicode blocks](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/voice/transcription/filters.py), and ★, ✓ and ✗ live in those. A reply that is only 👍 comes out empty.

Struck-through text goes as well: `~~₹500~~ ₹300` becomes `₹300`. Both projects do that on purpose, and I agree with it.

## The transcript won't show you

In both frameworks the filter only touches the text for the TTS. Pipecat's [source says so](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/services/tts_service.py): "The context keeps the text as it arrived." In LiveKit's [source](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/voice/generation.py), the raw LLM text goes to the chat history. (I didn't check the option that builds the transcript from TTS timestamps.) So your log can say "Your code is" with the code right there, while the caller got silence.

Look at the last stop instead. In LiveKit, put a tap at the end of the list:

```python print what the TTS really gets
async def tap(text):
    async for t in text:
        print("to TTS:", repr(t))
        yield t

session = AgentSession(..., tts_text_transforms=["filter_markdown", "filter_emoji", tap])
```

In Pipecat, the TTS service fires an `on_tts_request` event with the final text. I read that one, I didn't run it.

Missing in the tap means the filter ate it. There but not spoken means it's the TTS, and this note can't help you.

## Failure two: symbols that survive

^ Formatting still in the text the TTS gets
| In the reply | LiveKit defaults | Pipecat copy |
|---|---|---|
| `**500**rs` | asterisks left | clean |
| `**आप**का बिल` | asterisks left | clean |
| `**₹500` with no closing mark, a reply that got cut off | left | left |
| `• Dosa` | bullet left | bullet left |
| A Markdown table | all pipes and dashes left | all pipes and dashes left |
| `[1]` citation marks | left | left |
| `<b>`, `<br>`, `&amp;` | left | left |
| Emoji and keycaps such as 1️⃣ | clean | left |

- **Hindi suffixes.** LiveKit leaves bold alone if a letter or digit touches the marks from outside, with exceptions for Chinese, Japanese, Korean and Thai. With a space, as in `**बिल** ₹500`, Hindi is fine. [A pull request from 25 December](https://github.com/livekit/agents/pull/9509) adds the Indic scripts. It was open when I wrote this.
- **Pipecat's transform has no emoji rule.** It's a Markdown filter and doesn't claim more. It's also opt-in: with no `text_transforms` set, nothing gets stripped.
- **Tags may be left in for a reason.** `<break time="1s"/>` also passes through LiveKit untouched, and some engines want it. That's why I don't score it.

## Does it break when the text is streamed?

LLM text arrives in pieces, and `**` can be cut in half. So I also fed every reply in chunks of 1, 2, 3, 5 and 7 characters, word by word, and in 20 random splits.

**LiveKit gave the same text every time**, on all 49 replies. It holds text back until a mark can't pair up any more, and its [own tests](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/tests/test_transcription_filter.py) check several chunk sizes. That has a price. `Dial *121# for your balance.` looks like italics that never close, so everything after the star waited until the end of the line.

A filter without memory can't do that. Called once per chunk, my Pipecat copy changed its answer on 33 of the 49 replies in at least one split. Even word by word, 9 came out with different words or symbols. By default Pipecat hands it whole sentences, so you mostly don't hit this. From the [source](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/utils/string.py), bold that runs over two sentences still gets cut in half. In token mode every mark is at risk, and [its docs say so](https://docs.pipecat.ai/pipecat/learn/text-to-speech): a pattern that spans tokens "never matches".

So if you write your own `re.sub`, don't put it straight on the token stream.

## The old Pipecat filter turns 100000 into 1

If your code still uses `MarkdownTextFilter`, check this first. It's [deprecated since 1.14.0](https://docs.pipecat.ai/api-reference/server/utilities/text/markdown-text-filter), and by default it deletes any character repeated five times or more. I ran only that one regex:

```text the repeated-character rule from Pipecat 1.19.0
'Your loan is 100000 rupees.'  ->  'Your loan is 1 rupees.'
'Call 98000 00000.'            ->  'Call 98000 .'
'Extension 22222.'             ->  'Extension .'
```

[Someone reported it](https://github.com/pipecat-ai/pipecat/pull/5900) in September with a fix that wasn't merged. The rule is still in 1.19.0. Set `filter_repeated_sequences=False` or move to `strip_markdown`.

Vapi users have a different one to check. Its [formatting plan](https://docs.vapi.ai/assistants/voice-formatting-plan) removes anything inside `<...>` by default, with a few exceptions. From that description, "kids < 5 and adults > 60" looks risky. I haven't tested it.

## The fix

Start with the prompt: no Markdown, write "minus", "more than" and "press star" as words. I didn't measure how well models obey, so keep a filter behind it.

[voice_tts_safe_filter.py](/notes/voice_tts_safe_filter.py) is mine, one file, standard library. It turns the risky signs into words before it strips anything:

```python the line-start rules
if keypad:                                                   # the reply said press, dial or keypad
    s = re.sub(r"^\s*([*#])\s+(?=(?:to|for)\b)", lambda m: {"*": "star ", "#": "hash "}[m[1]], s)
s = re.sub(r"^\s*-\s+(?=\d+(?:\.\d+)?\s*(?:°|degrees?\b))", "minus ", s)
s = re.sub(rf"^\s*\+\s+(?=[{MONEY}\d])", "plus ", s)
s = re.sub(rf"^\s*>\s*(?=[{MONEY}\d])", "more than ", s)
```

It works one character at a time, so chunk size can't change the result, and it never holds more than 160 characters. In LiveKit it replaces the defaults. I ran it through LiveKit's own TTS step with a fake TTS behind it, not in a live call:

```python LiveKit
from voice_tts_safe_filter import stream
session = AgentSession(..., tts_text_transforms=[stream])
```

For Pipecat in sentence mode, wrap `speakable(text)` in an async function that takes `(text, text_type)`. I haven't run that inside Pipecat. Each sentence is on its own there, so after "Press 1 for sales." with a full stop, a `* to hear this again` line loses its star.

^ The same replies, plus 24 new ones written after the filter was finished
| Filter | First 49, right | 24 new, right |
|---|---|---|
| LiveKit 1.9.7 defaults | 31 | 15 |
| Pipecat 1.19.0 `strip_markdown`, copy | 31 | 17 |
| My filter | 48 | 21 |

The 48 means little, since I wrote the filter against that set. The 21 is a bit more honest, but I still knew my own rules when I wrote those replies. I corrected one expected answer after the run and left the filter alone.

What it still gets wrong:

- **`- ₹20 fee`** loses its minus. `- ₹499 plan` is a list item and looks the same. No regex can tell them apart.
- **A list of temperatures** goes negative. `- 5 degrees on Monday` as a list item becomes "minus 5 degrees on Monday". If your agent reads forecasts, take that rule out.
- **✅ and ❌** used as yes and no are dropped. ✓ and ✗ are read as "yes" and "no" inside a line, but at the start of one they count as bullets, so `✗ Parking` becomes "Parking".
- **Links over 160 characters** stay in whole, address included, because the filter stops waiting. LiveKit's default handles those. Long italics and long code keep their marks too.
- **`2**3`** becomes `23`, and a lone `**` disappears. Both other filters keep them.
- **`→`** stays in.
- **`# to go back, or press 9`** loses the hash, because "press" comes too late.
- **The words are English.** For a Hindi bot, change them.

## Test your own filter

Three files in one folder: [voice_tts_filter_check.py](/notes/voice_tts_filter_check.py), [voice-tts-replies.json](/notes/voice-tts-replies.json) and, for the second set, [voice-tts-replies-2.json](/notes/voice-tts-replies-2.json).

```bash any function, as module:name
python voice_tts_filter_check.py livekit
python voice_tts_filter_check.py mymodule:clean
python voice_tts_filter_check.py voice_tts_safe_filter:stream --set voice-tts-replies-2.json
```

It prints what was lost, what was left and whether chunking changes the result, and exits with 1 if anything fails. The expected texts are my opinion. Edit them, and add the replies your agent really gives.

If the words are all there and the pause is in the wrong place, that's a different bug: [the sentence splitter](/notes/voice-agent-sentence-splitter-test).

## Quick answers

### Why does my voice agent say "asterisk"?

Markdown reached the TTS. Either no filter is on, or the bold mark didn't match: never closed, stuck to a letter, or split across tokens in a filter that sees one token at a time.

### Can I turn LiveKit's filters off?

Yes, `tts_text_transforms=None`. Then nothing is deleted, and every asterisk your LLM writes goes to the TTS.

## Sources

- [LiveKit docs: text transforms](https://docs.livekit.io/agents/multimodality/text/)
- [LiveKit Agents 1.9.7: filters.py](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/voice/transcription/filters.py)
- [LiveKit pull request 9509: emphasis before Indic suffixes](https://github.com/livekit/agents/pull/9509)
- [LiveKit pull request 9496: content of inline code](https://github.com/livekit/agents/pull/9496)
- [Pipecat 1.19.0: strip_markdown.py](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/utils/text/transforms/strip_markdown.py)
- [Pipecat 1.19.0: markdown_text_filter.py](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/utils/text/markdown_text_filter.py)
- [Pipecat docs: text to speech](https://docs.pipecat.ai/pipecat/learn/text-to-speech)
- [Pipecat pull request 5900: repeated letters and digits](https://github.com/pipecat-ai/pipecat/pull/5900)
- [Vapi docs: voice formatting plan](https://docs.vapi.ai/assistants/voice-formatting-plan)

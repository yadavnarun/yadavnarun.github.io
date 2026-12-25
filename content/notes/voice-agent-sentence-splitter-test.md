---
name: The splitter that pauses at "Shri."
kind: Experiment
short: I fed 72 phone replies to the sentence splitters in LiveKit, OpenAI's voice SDK and Pipecat, token by token, and counted every cut in the wrong place.
metaTitle: Voice Agent Pauses Mid-Sentence: Sentence Splitter Test
metaDesc: Pass/fail test of the sentence splitters in LiveKit, OpenAI Agents voice and Pipecat on prices, names, addresses, Hindi and Hinglish, plus a small patch.
h1: Your voice agent pauses mid-sentence because of a full stop
published: 2026-12-25
updated: 2026-12-25
order: 29
group: Engineering
services: voice-ai-agents
related: voice-agent-latency-wrong-span, phone-audio-sounds-wrong-voice-agent, hindi-text-breaks-python-search-libraries, voice-agent-end-of-turn-defaults, voice-agent-tts-text-filter-removes-words
---

If your voice agent pauses inside a name, an address or an amount, look at the sentence splitter between the LLM and the TTS. It can take the full stop in "Shri." or "Opp." for the end of a sentence and send the two halves separately. All the framework splitters I tested do this on some Indian English and Hindi short forms. A small rule on top of the splitter removes most of those cuts.

## The result

I made up 72 short replies a phone agent might say, marked where each sentence really ends, and streamed them through each splitter token by token.

^ 72 replies with 78 sentence ends inside them, fed as o200k_base tokens. Rows are alphabetical. The Pipecat rows are my copy of its logic, with sentencex 1.0.42 instead of the 1.0.38 it pins. Wait is how many characters arrive after a real sentence end before the chunk goes out.
| Splitter | Replies cut perfectly | Wrong cuts | Missed ends | Wait, median | Wait, longest |
|---|---|---|---|---|---|
| LiveKit basic, 1.9.7 | 42 | 27 | 19 | 8 | 14 |
| LiveKit blingfire, 1.9.7 | 64 | 6 | 5 | 8 | 17 |
| OpenAI Agents voice, 0.30.0 | 30 | 37 | 25 | 4 | 9 |
| Pipecat 1.19.0 logic, set to English | 58 | 13 | 3 | 2 | 6 |
| Pipecat 1.19.0 logic, set to Hindi | 61 | 8 | 5 | 2 | 3 |
| pySBD 0.3.4 in English, inside LiveKit's stream | 51 | 16 | 13 | 8 | 13 |

**Don't read these as error rates.** The set is small, made up, and packed with traps on purpose. Normal replies should have far fewer. It tells you which kind of text breaks which splitter.

A wrong cut is the one people hear. A missed end only means the next chunk goes out later. Some missed ends are also knock-on damage: after a wrong cut, the leftover is too short to go out alone, so it gets glued to the next sentence.

^ Replies with at least one wrong cut, out of 6 per row
| Text | LiveKit basic | LiveKit blingfire | OpenAI voice | Pipecat, English | Pipecat, Hindi | pySBD, English |
|---|---|---|---|---|---|---|
| Money: Rs. 4,500, $29.99 | 4 | 0 | 4 | 0 | 0 | 0 |
| Time: 5 p.m., 10.30 | 0 | 0 | 4 | 2 | 0 | 2 |
| Titles: Dr., Shri., Smt., Adv. | 4 | 2 | 6 | 3 | 3 | 4 |
| Initials: R.K. Menon | 0 | 0 | 5 | 0 | 0 | 0 |
| Address: Opp., Nr., Plot No. | 4 | 1 | 6 | 1 | 1 | 2 |
| Short forms: Pvt. Ltd., approx. | 5 | 0 | 5 | 1 | 1 | 2 |
| Email, web, version numbers | 4 | 0 | 0 | 0 | 0 | 1 |
| Decimals | 1 | 0 | 0 | 0 | 0 | 0 |
| Lists | 0 | 0 | 0 | 1 | 1 | 0 |
| Plain English | 0 | 0 | 0 | 0 | 0 | 1 |
| Hindi | 3 | 2 | 3 | 3 | 0 | 3 |
| Hinglish | 2 | 1 | 4 | 1 | 1 | 1 |

Here's what the TTS actually gets. `|` is where a new chunk starts:

```text real output, one per splitter
LiveKit basic      The shop is on the main road, Opp. | City Mall in Sector 9. | Parking is at the back.
LiveKit blingfire  The meeting will be chaired by Shri. | Sharma from the trust. | It starts at eleven.
OpenAI voice       I have booked you with Dr. | Rao for Tuesday. Please bring your old reports.
Pipecat, English   The shop is about, let me see, approx. | 3 km from the station. | A cab takes ten minutes.
Pipecat, Hindi     Yeh account hamare record mein Shri. | Gupta ji ke naam par hai. | Kya aap wahi hain ji?
pySBD, English     Your case was assigned to Adv. | Mehta this morning. | She will call you today.
```

I checked the text, I didn't listen to audio. How bad the gap sounds depends on your TTS. The effect itself is reported: a [LiveKit issue from 4 December](https://github.com/livekit/agents/issues/8931) describes the same pause in the middle of Turkish, Spanish, Dutch and Polish names and addresses.

## Which splitter are you running?

^ Read in the source of each version
| Framework | What cuts the text | When |
|---|---|---|
| LiveKit Agents 1.9.7 | [blingfire](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/tokenize/blingfire.py) plus rules for the danda and line breaks, chunks of at least 20 characters | Default around any TTS that can't stream, and in many TTS plugins |
| LiveKit Agents 1.9.7 | [basic](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/tokenize/_basic_sent.py), a set of regexes, at least 20 characters | Some plugins, for example [Sarvam](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-plugins/livekit-plugins-sarvam/livekit/plugins/sarvam/tts.py) |
| OpenAI Agents SDK 0.30.0 | [One regex](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/voice/utils.py): `.`, `!` or `?` followed by a space, or a Chinese or Japanese full stop, at least 20 characters | Default in the voice pipeline |
| Pipecat 1.19.0 | [sentencex](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/utils/string.py) plus rules for list numbers and quotes, no minimum | Default when it aggregates by sentence |

Not every setup uses one. LiveKit's Deepgram plugin sends words by default, and Pipecat has a token mode that skips splitting. If you're on one of those, this note isn't your bug.

pySBD isn't a default in these three. I added it because it's a common answer to "which library should I use", and [Coqui's TTS](https://github.com/idiap/coqui-ai-TTS/blob/main/TTS/utils/synthesizer.py) uses it.

NLTK isn't in the table because I couldn't run it fairly. It needs a separate model download, `punkt_tab`, that I didn't have. LiveKit has [a plugin for it](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-plugins/livekit-plugins-nltk/livekit/plugins/nltk/sentence_tokenizer.py), and Pipecat [dropped it in 1.12.0](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/CHANGELOG.md) in September. Old advice about Pipecat and NLTK no longer applies.

## Turn off LiveKit's text filters and "Rs. 4,500" breaks

Blingfire knows "Rs." and keeps the whole amount together. Until I sent it real tokens straight into the stream:

```text same splitter, same text, StreamAdapter with a fake TTS behind it
all at once      Your pending bill is Rs. 4,500 for this month. | Would you like to pay it now?
token by token   Your pending bill is Rs. | 4,500 for this month. | Would you like to pay it now?
```

Two things have to meet for that. First, the tokenizer: in o200k_base, the space before a number is a token of its own.

```text o200k_base
"is" " Rs" "." " " "4" "," "500"
```

cl100k_base and DeepSeek's tokenizer do the same. Second, `StreamAdapter` runs blingfire with `retain_format=True`, which keeps spaces. So at the moment the text ends in "Rs. ", the splitter returns two pieces: the sentence and one lonely space. The stream sees two pieces, decides the first one is finished and sends it.

You normally don't notice, because `AgentSession` puts [a Markdown filter](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/voice/transcription/filters.py) in front of the TTS and that filter glues the space back to the number. My main table includes it. Set `tts_text_transforms=None`, or use `StreamAdapter` on its own, and wrong cuts in my set go from 6 to 12. All the money ones come back.

The Node package has the same code. Without the filters, `@livekit/agents` 1.12.1 gave me the same chunks as Python on all 72 replies. I found no report of this one, so if you use the adapter alone, check yours.

## Hindi and Hinglish

- **The danda is fine if a space follows it.** LiveKit and Pipecat both end the sentence at `।`. Without a space, as in `है।रसीद`, blingfire in LiveKit holds both sentences together.
- **OpenAI's splitter doesn't know the danda.** A Hindi reply that only uses `।` is held to the end and goes out as one block.
- **`डॉ.`, `श्री.` and `रु.` get cut** by every splitter here except Pipecat set to Hindi. LiveKit's default gets `रु. 4500` right with the filters on and cuts the other two.
- **Tell Pipecat the language.** It takes it from the TTS settings and falls back to English. Set to Hindi, it got all six Hindi replies right.
- **But check your version.** I ran sentencex 1.0.42. Pipecat 1.19.0 [pins 1.0.38](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/pyproject.toml), and those Hindi titles were [added on 15 December](https://github.com/wikimedia/sentencex/commit/f2762563), for 1.0.39. So 1.19.0 as installed should still cut all three. I read that in its word list, I didn't run 1.0.38. Pipecat's main branch already pins 1.0.39.
- **Hinglish belongs to nobody.** "Shri." in Latin letters is on no list, in either setting.

pySBD's Hindi mode only ends a sentence at `।`, `!` or `?`. It missed 58 of the 78 ends, because most of my sentences end in a full stop. Don't use it for a mixed bot.

## How much text each one waits for

A full stop alone proves nothing. "Rs." could be the end, so every splitter waits for what comes next. That's the lookahead, and you pay for it in time to first audio.

Fed one character at a time, the smallest step there is:

^ Characters after the real sentence end, fed one by one
| Splitter | Median | Longest | What it's waiting for |
|---|---|---|---|
| LiveKit basic | 5 | 10 | The next word, because the Markdown filter holds it |
| LiveKit blingfire | 5 | 13 | The same, and longer after "p.m." |
| OpenAI Agents voice | 2 | 2 | A space and one more character |
| Pipecat, English | 2 | 6 | One more character, or the whole next word if unsure |
| Pipecat, Hindi | 2 | 3 | The same |

The minimum length costs more than that. For "Sure. Let me check that for you. It will only take a moment.", LiveKit needed 40 characters before the first chunk went out and OpenAI's 35, because "Sure." is under 20. Pipecat sent "Sure." after 7.

The minimum also hides mistakes. "Shri. Sharma will call you in the evening." survives LiveKit and OpenAI, because "Shri." is too short to go out alone. Pipecat cuts it. So if the pause only shows up in long sentences, that's why. In the main set I put every trap about 20 characters in or later (the earliest full stop is character 19), otherwise the test would have flattered the splitters with a minimum.

## The patch

You don't need a new splitter. Let yours decide, then veto the cuts you know are wrong:

```python the rule, from phone_splitter_guard.py
def joins(left: str, right: str) -> bool:
    """True if the full stop at the end of `left` is part of the sentence going on in `right`."""
    word = LAST_WORD.search(left)
    if not word or not right.strip():
        return False
    word = word.group(1).lower()
    first = right.lstrip()[0]
    if word in ABBR or first.islower() or (word in BEFORE_DIGIT and first.isdigit()):
        return True
    if re.fullmatch(r"(?:[^\W\d_]\.)*[^\W\d_]", word) and word not in ("i", "a.m", "p.m"):
        return True                                      # initials: "K.", "R.K."
    return bool(LIST_NUMBER.search(left))                # "1." or "Step 1." opening a sentence
```

It only says no to cuts the splitter proposes. With one false cut gone, the next real end often gets its own cut again, because the leftover is no longer too short. The price is some longer chunks: "The driver today is called Suresh K. He will call you" now stays together. And if your LLM writes everything in lowercase, take out the `first.islower()` check, or no full stop will end a sentence. With OpenAI's splitter that brings back four wrong cuts in my main set, after "a.m.", "p.m." and "etc.".

Where it plugs in:

```python one hook per framework
# LiveKit: wrap the TTS yourself
from livekit.agents import tts
from phone_splitter_guard import livekit_tokenizer
my_tts = tts.StreamAdapter(tts=my_tts, sentence_tokenizer=livekit_tokenizer())

# OpenAI Agents SDK: it's a plain setting
from agents.voice import TTSModelSettings, VoicePipelineConfig
from phone_splitter_guard import openai_splitter
config = VoicePipelineConfig(tts_settings=TTSModelSettings(text_splitter=openai_splitter()))

# Pipecat: once, at startup
from phone_splitter_guard import patch_pipecat
patch_pipecat()
```

- **LiveKit:** the adapter is for a TTS that doesn't stream. For streaming plugins, pass the tokenizer to the plugin: `tokenizer=` in Cartesia and Google, `word_tokenizer=` in ElevenLabs. The Sarvam plugin creates its own, and I found no constructor argument for it.
- **OpenAI:** `text_splitter` is any function that takes the buffer and returns what's ready and what's left.
- **Pipecat:** I found no argument for a custom splitter in the TTS service, so this replaces a function inside a module. It can break with any update. The cleaner way in is `LLMTextProcessor(text_aggregator=...)` in front of the TTS, with your own aggregator. I read that one in [the 1.19.0 source](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/processors/aggregators/llm_text_processor.py) and didn't run it. The TTS service's `text_transforms` won't help here, since they run after the cut.

^ Wrong cuts, before and after. The guard was tuned on the first set. After seeing the second I only made its word list stricter, which changed no score.
| Splitter | 72 replies, before | after | 36 new replies, before | after |
|---|---|---|---|---|
| LiveKit blingfire | 6 | 0 | 5 | 2 |
| OpenAI Agents voice | 37 | 2 | 23 | 5 |
| Pipecat, English | 13 | 2 | 12 | 4 |
| Pipecat, Hindi | 8 | 0 | 7 | 3 |

The right half is the honest one. A list only knows what's on it, and the new replies had "Soc.", "Late." and `इंजी.`, which weren't. Yours will have others. Collect them from your own transcripts.

## Without touching the splitter

**Ask the LLM for words.** "Say Doctor, never Dr." in the prompt removes the full stop at the source. It won't obey every time, so keep the guard.

**In LiveKit, rewrite before the cut.** `tts_text_transforms` runs ahead of the splitter, so this works for plugins without a tokenizer argument too:

```python LiveKit, tried with blingfire
from livekit.agents.voice import text_transforms

session = AgentSession(
    tts_text_transforms=[
        "filter_markdown", "filter_emoji",
        text_transforms.replace({" shri.": " Shri", " er.": " Engineer", " nr.": " near"}),
    ],
)
```

Keep the space at the start of each key. `replace` matches inside words. With `er.` as the key, my "a bit later." became "a bit latEngineer".

**Watch the open fixes.** On LiveKit there are pull requests for [Rs. and No.](https://github.com/livekit/agents/pull/8355) and for [host and file names](https://github.com/livekit/agents/pull/8353) in the basic splitter, and for [other languages' short forms](https://github.com/livekit/agents/pull/8932) in blingfire. All open on 25 December 2026. None of their lists has Shri., Er. or `डॉ.`.

## Run it on your own replies

[phone_splitter_test.py](/notes/phone_splitter_test.py) has all 108 replies with my labels and prints both tables. Put [phone_splitter_guard.py](/notes/phone_splitter_guard.py) next to it to get the patched rows. The commands are at the top of the file, and `--failures` prints every bad cut. Paste twenty real replies from your own logs into the list, mark the sentence ends with `|`, and trust that over my numbers.

What to know before you quote it:

- I labelled the main set before running anything on it. Other people would label a few differently, like the line that ends in a colon before a list.
- LiveKit, OpenAI's SDK and pySBD ran as installed. Pipecat wasn't installed, so I copied its splitting logic from the 1.19.0 source without the Markdown and tag handling. The copy agrees with the 40 expectations I took from Pipecat's own tests. I haven't run `patch_pipecat()` inside a real Pipecat bot.
- LiveKit's `StreamAdapter`, without a session, and OpenAI's voice pipeline also ran end to end with a fake TTS, one reply each. The TTS got the broken halves.
- Token boundaries come from o200k_base. Your provider may bundle several tokens into one message.
- One version of each. Splitters change every few weeks, so rerun it after an upgrade.

## Quick answers

### Why does my voice agent say "one" and then pause before each list item?

The splitter took "1." for a sentence. Pipecat [fixed that in November 2026](https://github.com/pipecat-ai/pipecat/issues/6561) for numbers at the start of a line. In my run it still cut after "Step 1.".

### Should I just raise the minimum chunk length?

It hides cuts near the start of a sentence and does nothing for the ones further in. The first audio also comes later, because the first chunk has to be longer.

## Sources

- [LiveKit Agents 1.9.7: blingfire tokenizer](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/tokenize/blingfire.py)
- [LiveKit Agents 1.9.7: basic tokenizer](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/tokenize/_basic_sent.py)
- [LiveKit issue 8931: cuts after non-English short forms](https://github.com/livekit/agents/issues/8931)
- [OpenAI Agents SDK 0.30.0: voice splitter](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/voice/utils.py)
- [Pipecat 1.19.0: sentence detection](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/utils/string.py)
- [Pipecat 1.19.0: text aggregator](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/utils/text/simple_text_aggregator.py)
- [sentencex: Indian titles and currency, 15 December 2026](https://github.com/wikimedia/sentencex/commit/f2762563)
